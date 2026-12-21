+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 1: A Write-Ahead Log for a Database That Watches"
date = "2026-12-07"
description = "gregoreo is a time series database in Python where alerting checks are materialized views evaluated in the write path. Everything in it is derived from one write-ahead log. This post is about building that log: the record format, telling a torn write from corruption, series definitions, and turning the log into something checks can be rebuilt from."
tags = [
    "databases",
    "storage",
    "monitoring",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 1 builds the write-ahead log that everything in gregoreo is rebuilt
from, and the recovery rule that tells a torn write from corruption: if
anything valid follows an invalid record, it wasn't a torn write. That rule
replaced a heuristic that treated the last 64 KiB of the file as a possible
torn tail, where about 1,600 acknowledged sample records could have been
silently truncated.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

# Gregoreo, part 1: A Write-Ahead Log for a Database That Watches

## The problem

I've spent a lot of time on the *outside* of time series databases: pushing
samples into them over Prometheus Remote Write, tuning them, waking up at
night because of them. A typical monitoring stack is several independent
systems: a time series database, a separate rule engine (vmalert,
Prometheus rules), Alertmanager, and then Ansible, Terraform or Puppet just
to get the rule files where they need to be. That shape has three costs:

- Latency and waste. Every N seconds the rule engine queries the
  database, whether anything changed or not. An alert can only fire at the
  next evaluation.
- Operational friction. Several processes, several configs, network
  traffic between them, versions to keep in sync, and each piece can fail
  on its own.
- No answer to "why". When an alert fired (or didn't), it's hard to
  tell which data it was decided on, and by which version of the rule.

## The thesis

`gregoreo` is an experiment in a different shape: a time series database in
Python where checks are part of the write path instead of a separate system
polling it. Every check is a materialized view over the stream of incoming
samples, and its state updates the moment the data arrives, with no timer
and no polling. Put in one sentence: *an alert is a materialized view over
metrics, so let the database compute it.* The name comes from the Greek
γρηγορέω, "to keep watch".

None of the individual pieces are new: stream processing, streaming
aggregation in vmagent and Kapacitor all exist. What I want to find out is how
far the combination goes, and to measure it honestly: time to detection,
CPU cost, behaviour under a traffic spike, and the places where it breaks.
It's a showcase, not a product.

## Why the WAL comes first

Every part of that design rests on one component. The write-ahead log is the
single source of truth, and the check engine is just another consumer of
it. Check state is derived data: because the database keeps history,
the state of any check can always be rebuilt by replaying the log. That one
property is what makes three otherwise separate problems the same
operation:

- a restart: rebuild every check from the log;
- a new check: warm it up from history instead of starting blind;
- a shard moving to another node: rebuild its checks there.

It also turns into a concrete list of requirements for the log, which is
what the rest of this post works through:

1. Once `append` returns, the record survives a crash.
2. After a crash, recovery can tell an interrupted write from real
   corruption, and never silently drops data it promised to keep.
3. Consumers can read the log back at any time, without side effects.
4. Every record has a stable address, so a check can say *exactly* which
   data a decision was based on.

## The record format

Every record is a fixed header followed by a variable-length payload:

```
CHECKSUM (u32) | LEN (u32) | LSN (u64) | TYPE (u8) | PAYLOAD (LEN bytes)
```

```python
_HEADER = struct.Struct("<IIQB")  # 17 bytes, little-endian, no padding
```

**The LSN is the byte offset.** A log sequence number could be a counter,
but making it the offset at which the record starts does two jobs at once.
It's the stable address from requirement 4: "this decision was based on
the samples at LSN 4096 and 4121" points at exact bytes in the file. And it's
a free sanity check during recovery: if I read a header at offset 4096 and it
claims `LSN = 1024`, it isn't a valid record, whatever its checksum says. A
record copied or shifted to the wrong place, or a read that lands in the
middle of one, can carry a perfectly valid checksum; it can't carry the
right offset. (It's not a cure-all. Stale records that happen to line up
exactly with current record boundaries still pass, which is one more reason
never to write before recovery has decided where the log really ends.)

**The checksum is seeded with the LSN and the type.** The CRC covers the
payload, but it starts from a CRC of `(LSN, TYPE)`:

```python
def _checksum(payload: bytes, rtype: int, lsn: int) -> int:
    return zlib.crc32(payload, zlib.crc32(_SEED.pack(lsn, rtype)))
```

So a payload that's intact but sits at the wrong position, or whose type
byte got flipped, fails the check. The length isn't covered directly, but a
wrong length means reading a different number of bytes as the payload, and
that almost never produces a matching CRC.

**`pwritev` + `F_FULLFSYNC` on every append.** Header and payload go out in
one vectored write at an explicit offset, and then the file is flushed:

```python
wrote = os.pwritev(self._fd, [header, payload], lsn)
if wrote < len(header) + len(payload):
    raise OSError("WAL - short write")
fcntl.fcntl(self._fd, fcntl.F_FULLFSYNC)
```

I develop on macOS, where plain `fsync` hands the data to the drive but does
not ask the drive to flush its own cache. `F_FULLFSYNC` does. On Linux the
equivalent is `fdatasync`. Syncing on every append is the slowest possible
choice, and for a project whose whole pitch is *low overhead* it can't stay
that way. But it gives recovery a very useful property, which is the next
section.

## Recovery: a torn write or corruption?

Recovery reads the file from offset 0 and validates each record: the offset
matches the LSN, the length is within bounds, the payload is fully present,
the checksum matches. The interesting question is what to do with a record
that fails.

There are two very different reasons a record can be invalid:

1. A torn write. The process or the machine died in the middle of an
   append, and the tail of the file holds half a record. This is *expected*
   (it's the exact scenario a WAL exists for), and the right response is to
   cut it off and carry on. The caller never got an acknowledgement for that
   append, so nothing promised is lost.
2. Corruption. Bits changed in a record that was acknowledged as
   durable. Silently truncating here would throw away data that was promised
   to survive, plus everything written after it. The right response is to
   stop and scream.

Syncing after every append is what makes these distinguishable: since each
append waits for the previous one to be durable, **a torn write is always
the last thing in the file**. Nothing valid can ever follow it.

It's tempting to turn that around and say "so the first invalid record must
be the torn tail, truncate there". That's a legitimate design, and real
databases make that call, but it quietly merges the two cases: corruption in
the middle of the log would then be "repaired" by cutting off every
acknowledged record after it, without a single error. The property works
the other way round: **if anything valid follows an invalid record, it
wasn't a torn write.**

The scan is sequential, so I always know exactly where the invalid record
*starts*: the previous one was valid. What I don't know is where it *ends*.
Its length field is just as untrustworthy as the rest of it, so there's no
jumping over it to see what comes next. This is where making the LSN equal
to the offset pays off a second time. Every later position in the file can
be tried as the start of a record, and a header whose LSN equals its own
position *and* whose checksum matches isn't a coincidence. It's a real
record:

```python
except _InvalidRecord as invalid:
    if self._valid_record_after(invalid.offset, size):
        raise WalCorrupted(f"WAL corrupted at offset {invalid.offset}") from None
    self._truncate(invalid.offset)
    end = invalid.offset
```

```python
for pos in range(offset + 1, size - _HEADER.size + 1):
    checksum, length, lsn, rtype = _HEADER.unpack_from(data, pos)
    if lsn != pos or length > MAX_PAYLOAD_SIZE:
        continue
    start = pos + _HEADER.size
    if start + length > size:
        continue
    if checksum == _checksum(data[start:start + length], rtype, lsn):
        return True
return False
```

It's a linear scan over the rest of the file, but it only runs when recovery
actually hits an invalid record, and the `lsn != pos` check throws away
almost every position before any CRC gets computed.

My first attempt here was a heuristic instead: no record is larger than the
header plus the maximum payload, so an invalid record more than that far
from the end can't be the last one. True, but the window is measured in
bytes, not records. A sample record is 41 bytes, so the last 64 KiB hold
about 1,600 of them, and corruption in any of those would have been
mistaken for a torn write and silently truncated, taking hundreds of
acknowledged samples with it. Exactly the failure the whole mechanism
exists to prevent.

One case stays genuinely ambiguous: if corruption hits the very last
record, nothing follows it, and it looks exactly like a torn write. Recovery
truncates it. That's one acknowledged record at most, and there's no way to
tell the difference from the file alone.

My first version of this loop had a bug worth mentioning because it's so
easy to write. On an invalid record that *wasn't* in the tail it did
`continue` without moving the offset. The next iteration read the same
header, found it invalid again, and so on, forever. Recovery on a corrupted
file didn't fail; it hung. "Skip this record" isn't an option in a log where
you only know where the next record starts if the current one is valid, so
the only honest outcomes are *truncate* or *raise*.

The other bug came from keeping the write position in a global initialised
to zero: calling `append` before recovery wrote the new record at offset 0,
right over the start of an existing log. The fix was to make "not recovered
yet" an explicit state. The write position is `None` until recovery
finishes, and both `append` and `read` refuse to run until then.

That split between `recover` and `read` turned out to matter for requirement
3 as well. `recover` runs once, at startup, and is allowed to *modify* the
file (cut off a torn tail). `read` is what consumers use at any time later;
it only ever looks at records below the durable end and never touches the
file. A check warming up from history must not be able to truncate the log
under the writer's feet.

## Samples need series definitions

A sample record is the easy part, three fixed-width fields:

```
SERIES_ID (u64) | TIMESTAMP (u64) | VALUE (f64)
```

But a time series isn't identified by an integer. It's identified by its
label set: `{__name__="cpu", host="a"}`. Writing all the labels into every
sample would make the WAL many times larger than the data it carries, so,
like Prometheus does in its own WAL, samples refer to a numeric series ID,
and a separate definition record introduces that ID once:

```
SERIES_ID (u64) | LABELS_COUNT (u8) | N × (NAME_LEN (u8) | NAME | VALUE_LEN (u8) | VALUE)
```

That one record type forced more decisions than everything else so far.

**The definition has to carry the series ID.** My first draft of the format
had only the labels. That looks complete until recovery has to connect a
sample saying "series 7" with a definition that doesn't say which series it
defines. Assigning IDs implicitly from the order of definitions would work,
until the day definitions get compacted or written out of order.

**The label set has to be canonical.** `{"host": "a", "__name__": "cpu"}`
and `{"__name__": "cpu", "host": "a"}` are the same series. Labels are
sorted by name before they're used as a key or written anywhere, so the same
series always produces the same bytes and the same lookup key. In Python that
also means the key is a tuple of pairs, not a list: my first attempt at
`dict[list[tuple[str, str]], int]` failed the moment I used it, because lists
aren't hashable.

**A definition must come before the first sample.** Recovery enforces it: a
sample for an unknown series ID is an error, not something to skip. On the
writing side it falls out of the next decision.

**There is one public write operation.** Callers shouldn't think about
definitions at all. `append(labels, timestamp, value)` looks the series up
by its labels and, if it's new, writes a definition first and the sample
second. Three samples across two series end up in the log as:

```
DEFINITION  SAMPLE  SAMPLE  DEFINITION  SAMPLE
```

**Samples arrive in order, per series.** A sample whose timestamp isn't
after the last one in its series is rejected before it reaches the log.
That's a storage rule in most TSDBs, but here it has a sharper reason:
checks measure time *from sample timestamps*, never from the wall clock. A
debounce of "five minutes" means five minutes of data, so replaying the log
reproduces exactly the same pending and firing states. An out-of-order sample
would move a check's clock backwards.

**Length prefixes are a format limit, so they're checked before writing.**
With `u8` lengths a label name or value can be at most 255 bytes of UTF-8.
Encoding happens before anything touches the file, so an oversized label
fails the append without leaving half a definition in the log.

The decoding side is where I made the classic mistakes. `struct.unpack`
always returns a tuple, even for one field, so `count = _U8.unpack(...)`
gives you `(3,)`, and `range((3,))` blows up. And a variable-length format
needs a running position: computing offsets from the loop index works for
exactly one label and silently reads garbage for the second. The version
that works walks a cursor through the payload and insists it ends exactly at
the end:

```python
pos = _DEFINITION.size
for _ in range(count):
    pair = []
    for _ in range(2):
        (n,) = _U8.unpack_from(payload, pos)
        pos += _U8.size
        raw = payload[pos:pos + n]
        if len(raw) != n:
            raise WalCorrupted("truncated definition")
        pair.append(raw.decode("utf-8"))
        pos += n
    pairs.append((pair[0], pair[1]))
if pos != len(payload):
    raise WalCorrupted("trailing bytes in definition")
```

## One log, many views

At this point the log could store and recover data, but nothing could stand
on it yet. The step that connected it to the thesis started as a refactor
towards Domain-Driven Design, done mostly to pull apart a single module that
mixed the binary format, file I/O and in-memory state.

The thing that made it click: **WAL records are domain events.** A
definition record *is* "a series was defined"; a sample record *is* "a
sample was appended". The WAL itself goes back to knowing nothing but
`(lsn, type, bytes)`, and one adapter translates between records and events.

```
gregoreo/
├── domain/            # Labels, Sample, Series, events, SeriesRegistry, Projection
├── infrastructure/    # WriteAheadLog (bytes), WalEventLog (events <-> records)
└── application/       # TimeSeriesStore: the write path
```

When an event comes back out of the log it comes with its position:

```python
@dataclass(frozen=True, slots=True)
class Recorded:
    lsn: int
    event: DomainEvent
```

That's requirement 4 made concrete. Whatever consumes the log never sees a
bare event. It always knows *which* record it's looking at, and a future
decision trace can cite it.

The series registry (which series exist, under which IDs) has two
methods. `record` decides which events a write produces and changes
nothing; `apply` is the only place state changes, and it's the same code
path for a live write and for recovery:

```python
def record(self, labels: Labels, sample: Sample) -> list[DomainEvent]:
    series = self._by_labels.get(labels)
    if series is not None:
        series.ensure_accepts(sample)
        return [SampleAppended(series.id, sample)]
    series_id = SeriesId(max(self._by_id, default=0) + 1)
    return [SeriesDefined(series_id, labels), SampleAppended(series_id, sample)]
```

And a check, as far as the log is concerned, is just one more thing with an
`apply`:

```python
class Projection(Protocol):
    """A materialized view over the log, e.g. the state of a check."""
    def apply(self, entry: Recorded) -> None: ...
```

The write path is then short enough to read as the design itself:

```python
def append(self, labels, timestamp, value) -> int:
    events = self._registry.record(Labels.of(labels), Sample(timestamp, value))
    lsn = -1
    for event in events:
        lsn = self._log.append(event)          # durable first
        self._dispatch(Recorded(lsn, event))   # then registry + every projection
    return lsn
```

A few decisions are hiding in those lines.

**Views are updated after the record is durable, not before.** Evaluating a
check before the sync would shave the fsync off detection time, but a crash
in between would leave a check that already reacted to data the log no
longer has, and replaying the log would then produce a *different* history
of decisions than the one that actually happened. For a database whose whole
point is that check state can always be rebuilt, "rebuilt" has to mean
"identical". So: durable first, react second. That makes the cost of the
sync part of the time to detection, which is exactly why it needs to get
cheaper (see the open questions).

**`apply` must be deterministic and side-effect free.** If replaying the log
rebuilds check state, then `apply` will run many times for the same record:
on every restart, on every warm-up. Sending a notification from inside it
would send it again each time. Reacting to a state change is a separate step
that happens *after* `apply`, and only on the live path.

**Restart, a new check, and recovery are the same code.** On startup the
store recovers the log and feeds every entry to the registry and to all
projections. A check added while the database is running is warmed up from
history through the read-only `read`, then joins the live path:

```python
def subscribe(self, projection: Projection) -> None:
    for entry in self._log.read():
        projection.apply(entry)
    self._projections.append(projection)
```

There's no "load check state from somewhere" code path at all. State is
whatever the log says it is.

**Recovery is no longer something you call.** It runs in the store's
constructor, so a store that hasn't been recovered can't exist, and the
"`append` before recovery" bug from earlier isn't just fixed, it's
unrepresentable.

### What *is* the aggregate, though?

The part of the DDD exercise I'm least sure about is the aggregate. Right
now it's `SeriesRegistry`, every series in the database in one object.
That's not an accident: the invariants that matter at this stage are global.
One label set maps to exactly one series, and IDs are unique. You can't
enforce "this label set doesn't exist yet" from inside a single series.

But an aggregate that spans the whole database is a smell, and `gregoreo`'s
own design argues against it. The plan is to shard by entity: a mandatory
key label decides which shard a series belongs to, so every check about one
entity has all its data locally, and a series never changes shards. In that
world there's naturally one log and one registry *per shard*, not one for
everything. The global invariants shrink to "unique within a shard", which
is exactly the scope a shard can enforce on its own.

## Open questions

- Group commit, and what it does to detection time. One `F_FULLFSYNC`
  per sample is correct and slow, and because views are updated only after
  the sync, its cost lands directly in time to detection. Batching appends
  into one sync is the obvious fix, but it has to keep the recovery argument
  intact. A batch of separate records goes out in one write, and the disk is
  free to persist its pages in any order, so a torn batch *could* leave a
  valid record behind an invalid one, and recovery would cry corruption.
  Keeping a batch within one OS page doesn't save it: the page is a unit of
  memory, not of atomic writes to disk, and pages tear (that's what
  PostgreSQL's `full_page_writes` and InnoDB's doublewrite buffer exist
  for). The plan is the one Prometheus uses: **a batch is a single record**,
  many samples under one checksum. Atomicity then comes from the CRC, not
  from the hardware. A torn batch is simply one invalid record, and nothing
  valid follows it. What's left to decide is when a batch closes: after N
  samples, after a time budget, or at the end of a scrape.
- Rule versions belong in the log. For a decision trace to be true, and
  for replay to reproduce the same decisions, it has to be known which
  version of a check was active at each LSN. Checks are configured through
  GitOps, so deploying a new version probably needs to be an event in the log
  too, something like `CheckDeployed(namespace, commit)`, not just a config
  reload in memory.
- Time comes from the data, which makes missing data special. Checks
  have a `debounce` (how long a condition must hold before firing) and a
  `resolve_debounce` (how long it must be false before resolving), each
  either as a number of evaluations or as a duration. An evaluation is every
  incoming sample of any series the check reads, and a duration is measured
  between sample timestamps. That keeps replay deterministic, but it raises
  two questions. First, gaps: if a condition was true at `t₀` and the next
  sample arrives an hour later, was it true for the whole hour? The plan is a
  maximum gap: longer than that and the debounce starts over, similar to
  staleness in Prometheus. Second, silence: with no samples nothing moves,
  so a check can't notice that its data stopped. That's deliberately not the
  checks' job. Absent data will be covered by a system alert, the one place
  where a real clock is allowed, because it observes the process rather than
  deriving anything from the log.
- What a failing check does to the write path. A projection that raises
  in `apply` runs after the record is durable. The write is safe; the check
  is now behind. Whether it should be quarantined, retried, or allowed to
  stop the shard is an open design question.
- Replaying from zero doesn't scale. Rebuilding every check from the very
  first record works while the log is small. Long term it needs segments,
  snapshots of check state tagged with the LSN they cover, and per-consumer
  positions so a restart only replays the tail.
- Sharding by entity. The mandatory key label is a rule for `Labels`
  that doesn't exist yet, and per-shard registries change where series IDs
  come from.
- Series ID allocation. `max + 1` is fine as long as series are never
  deleted. With deletion or compaction it would reuse IDs.
- `u8` label lengths. 255 bytes covers every label I've seen in
  practice, but Prometheus doesn't impose that limit, so `u16` for values
  might be the more honest format.

Next up: the first real checks on top of this log, and the first
measurements of whether evaluating them in the write path actually beats
polling.

Code is on [GitHub](https://github.com/tczerminski/gregoreo) if you want to
poke at it.

---

Corrections, 2026-12-20:

- The listing of `SeriesRegistry.record` left out the line
  `series.ensure_accepts(sample)`, the order check that rejects an
  out-of-order sample before anything reaches the log. The listing now
  shows it, as in the code of 7 December.

Updates, 2026-12-20 (true when published, changed since):

- Group commit was built two days later as planned here: one record per
  batch under one CRC, with the caller closing the batch (ADR 0013).
- gregoreo has been Linux only since 15 December: `F_FULLFSYNC` is gone,
  and the WAL syncs with `fdatasync` (ADR 0052).
- A projection whose `apply` raises is quarantined (ADR 0007). Check
  versions are in the log as `ConfigApplied` (ADR 0026), and checks'
  decisions are recorded there too (ADR 0049).
- The log is split into segments, each starting with a snapshot of the
  state, and the maximum gap exists as described (ADR 0005, 0025, 0027).

<!--
Sources checked 2026-12-20:
- gregoreo commit 5628a1c (2026-12-07): gregoreo/infrastructure/wal.py
  (header "<IIQB" = 17 bytes, _checksum, pwritev + F_FULLFSYNC, recover,
  _valid_record_after, _scan, MAX_PAYLOAD_SIZE = 1 << 16),
  gregoreo/infrastructure/event_log.py (sample "<QQd" = 24 bytes, 41 with
  the header; definition format, u8 limits, _decode_definition),
  gregoreo/domain/registry.py (record/apply, max + 1, UnknownSeries),
  gregoreo/domain/series.py (ensure_accepts), gregoreo/domain/labels.py,
  gregoreo/domain/events.py (Recorded), gregoreo/domain/projection.py,
  gregoreo/application/store.py (append, subscribe, recovery in __init__),
  README.md (layout).
- 64 KiB / 41 B = 1,598 sample records.
- origin/master ADRs 0002, 0003, 0004, 0005, 0007, 0013, 0025, 0026, 0027,
  0049, 0052 for the updates; event_log.py on origin/master still uses u8
  label lengths.
-->
