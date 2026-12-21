+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 6: The Log at the Heart, and Facts That Explain Every Alert"
date = "2027-01-11T09:00:00+01:00"
description = "Part 6 of gregoreo: why domain-driven design and event sourcing fit an alerting database, how each decision is written with the sample that caused it and never changed, why the audit log is the one to explain an alert from, and how one writer lets every other process work alone."
tags = [
    "databases",
    "event-sourcing",
    "domain-driven-design",
    "monitoring",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 6 is about the program around the log: facts that are never changed,
each check decision written in the same WAL record as the sample that
caused it, and an audit log that keeps those decisions after retention
deletes the samples. The audit grows with edges and the WAL with samples: a
series scraped every 15 s writes 5,760 samples a day, and one that fires
and resolves once that day writes five decisions.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Sources (gregoreo repository, worktree .worktrees/audit-fixes, branch
audit-fixes at 7c51445, 49 commits ahead of origin/master; unless said,
the same text is on origin/master):

- "A time-series database that runs alerting checks in the write path, so
  every alert can be replayed and explained ... from one log": AGENTS.md,
  "What gregoreo is".
- The worked example (WAL entries at 170, 245, 283, 325, 350, 420, 445,
  498, 543, 674, 699, 752; causes 325, 420, 420, 674, 674; version
  a5cb19729ae9f42c; seven audit entries at 170, 325, 420, 420, 543, 674,
  674, identical after a close and a reopen; nothing quarantined):
  scripts/gregoreo-6/worked_example.py in this repository, run on
  2026-12-20 in the gregoreo dev container (docker compose --profile dev
  run --rm -T dev uv run --locked python - < worked_example.py) against
  audit-fixes at 7c51445. MemoryMedium (DiskMedium needs os.fdatasync,
  Linux only), open_tenant_store with the Refusing notifier, one check
  {"type": "threshold", "name": "cpu_high", "matcher": {"job": "api"},
  "threshold": 0.9, "debounce": 2}, samples 0.5, 0.95, 0.97, 0.4 of
  cpu{host="a", job="api"} 15 s apart, one append_batch and one deliver()
  each. The WAL is read back through TenantLog(medium, read_only=True).
  The LSNs are byte offsets and depend on the check's name and labels.
- Every ingest uses the Refusing notifier: ADR 0065;
  gregoreo/ingest/application/delivery.py.
- File sizes after the run (same script): audit.log 825 bytes, the WAL
  segment 797 bytes, the series catalog 156 bytes.
- Immutability: facts frozen dataclasses (AGENTS.md, "Facts are domain
  events"); audit.log append-only (ADR 0031 Decision); a segment header's
  PREV_HASH, the SHA-256 of the previous segment's records, the active
  segment not chained yet (ADR 0027); audit records carry CRCs and no
  hashes, hash-linked chunks planned (ADR 0031 amendment); "the log below
  an LSN never changes" (docs/glossary.md, "Shard timeline"); compaction
  proves a .col lossless before anything is written
  (gregoreo/compact/docs/compaction.md).
- Entry sizes: a sample entry is 25 bytes (325 to 350 in the run); a phase
  change 45 + n and an alert change 33 + n + G bytes, n the check name's
  bytes, G the group's labels, 4 for the empty group:
  gregoreo/facts/infrastructure/decision_codec.py docstring. With
  "cpu_high", 53 and 45 bytes; 445 to 498 in the run is 53.
- BACK u16, the distance back from the decision's entry: decision_codec.py;
  ADR 0067 Decision 3 and 11.
- 14 kinds in the DomainEvent union, frozen dataclasses, Recorded(lsn,
  event, cause): gregoreo/facts/domain/events.py. DATA_EVENTS =
  {SampleAppended, SeriesDefined}: gregoreo/facts/domain/audit.py.
- TRANSITIONS, 13 rows keyed by (before, after, cause), IllegalTransition:
  gregoreo/facts/domain/checks/phases.py.
- SeriesRegistry.record (changes no state) and apply ("the only place
  state changes"): gregoreo/ingest/domain/registry.py. Check.apply:
  gregoreo/facts/domain/checks/check.py. Live tentative decide and the
  comparison: gregoreo/ingest/application/deciding.py. On replay the state
  changes when the sample is applied (TimeSeriesStore._dispatch, case
  SampleAppended: projection.apply, then check.decided() to the ledger);
  a recorded SeriesPhaseChanged or AlertChanged is only held to what was
  just decided (case SeriesPhaseChanged | AlertChanged):
  gregoreo/ingest/application/store.py.
- Decisions in their sample's record, the four options, replay recomputes
  and compares, DecisionMismatch, quarantine at the sample, the recorded
  decisions stay ("the WAL is the truth"), the comparison window (from the
  newest snapshot; verify's full read sees no further), the rule that a
  change of evaluate changes the identity, no re-arm (remove, restart, add
  back, restart; state before the hot tail lost), a unit over 64 KiB
  refuses its sample, per-edge bytes (.seg 45 + n, .col 2.5 to 5.5 B,
  audit 65 + n + L, 115 B for L = 42, about 1.1 B a compacted sample,
  0.85%, audit retention or summarising required): ADR 0049 (on master;
  the cost list in Consequences). Tests: tests/test_decision_mismatch.py
  (three ways to differ). EVALUATION_SEMANTICS: ADR 0056;
  gregoreo/facts/docs/gotchas.md.
- The audit written after the WAL and synced before the acknowledgement,
  a second synced record, not part of the commit; SOURCE_LSN; catch-up
  idempotent by SOURCE_LSN: ADR 0031 ("One write, one record, one sync:
  group commit (ADR 0013)", "A projection written after the WAL", "Catching
  up is idempotent by SOURCE_LSN"). Order checked in the code:
  TimeSeriesStore.append_batch (gregoreo/ingest/application/store.py)
  writes and syncs the records, dispatches them, then calls _audit, then
  returns; AuditLog.append (gregoreo/facts/infrastructure/audit_log.py)
  appends synced records.
- One writer, rejected options (a log per process, several writers), the
  wall clock in deliver, ticks as facts: ADR 0032, amendment of
  2026-12-13.
- Layout, architecture test rule 9 (read_only=True outside ingest),
  deliver following the audit into a journal, "the gap, said plainly" (no
  UDS port, no Delivered, Refusing, delivery_failing): ADR 0065;
  gregoreo/deliver/README.md; no AF_UNIX in gregoreo/ (grep, 2026-12-20).
  compact runs inside ingest: gregoreo/compact/README.md.
- Compaction built in a spawned child; the records written in slices on
  ingest's writer thread between batches and committed by
  SegmentCompacted: gregoreo/compact/docs/compaction.md.
- The audit: every domain event but raw data, kept past retention, written
  after each WAL write and before the acknowledgement, one record one sync
  per write, option 4 (facts only in the audit) rejected: ADR 0031. Read
  whole at every start: ADR 0031 Consequences and ADR 0042 "Not in scope".
  Hash-linked chunks planned: ADR 0031 amendment 2026-12-13.
- The audit written inside TenantLog, behind its delete guard:
  gregoreo/facts/infrastructure/tenant_log.py (comment at the _audit
  field). An external reader rejected because "a plugin that misses a
  record loses it for good": ADR 0031 option 2. The audit as its own
  process copying facts from the WAL, retention waiting for its progress
  reported back as a fact "as SegmentCompacted does" (the name
  SegmentAudited is provisional, not in the ADR), not built: ADR 0031 amendment of 2026-12-13
  (on origin/master).
- A .col replaces its .seg and is, once committed, the segment's only
  copy: ADR 0040, "A .col replaces its .seg".
- Derived files, three conditions, snapshots and segments not derived:
  ADR 0018. Approved stateful exceptions (audit, catalog): AGENTS.md
  "Source of truth".
- Problems as facts, only transitions: ADR 0038.
- Facts form a causal DAG; one cause per fact; "nothing changes in the
  code today": ADR 0067.
- DDD rules, option 2 (a full tactical framework) rejected, no synonyms:
  ADR 0048. The cost of a polling stack: ADR 0001.
- A start reads the hot tail; part 10 has the bytes (ADR 0042).
- The writer thread and its hand-off queue, the store takes no lock:
  ADR 0033; gregoreo/ingest/infrastructure/writer.py (queue.Queue,
  threading.Lock in Writer). "Never drops writes silently; backpressure":
  ADR 0032 SLA table. Readers need no lock (CRC), damage believed on a
  second look: ADR 0032 and its amendment of 2026-12-14. One tenant per
  process, one ingest per data directory: gregoreo/ingest/README.md.
  Sharding, one shard today, a shard's processes on one ReadWriteOnce
  volume and talking over Unix domain sockets, aggregating shards with
  provenance, the two rejected alternatives, none built: ADR 0020 and its
  amendment of 2026-12-17.
- Prior art, fetched 2026-12-20 (by the review of this part): Martin
  Thompson, "Single Writer Principle", Mechanical Sympathy, 22 September
  2011 ("owned by a single execution context for all mutations");
  sqlite.org/wal.html ("there can only be one writer at a time"); Kafka
  3.9 design docs, Replication ("All writes go to the leader of the
  partition"). Goldratt's theory of constraints is named without a quote.

Every ADR linked below is on origin/master (checked with git show
origin/master:<path> on 2026-12-20).
-->

# Gregoreo, part 6: The Log at the Heart, and Facts That Explain Every Alert

[Part 1](/posts/write-ahead-log-from-scratch/) built a write-ahead log,
[part 2](/posts/gregoreo-checks-in-the-write-path/) put alerting checks
into its write path, and parts [3](/posts/gregoreo-remote-write/) to
[5](/posts/gregoreo-tested-like-sqlite/) were about what goes into that
log, how it shrinks, and how it is tested. This part is about the shape of
the program around the log: event sourcing, domain-driven design, and
processes that share nothing but files.

The project's instructions open with one sentence: a time-series database
that runs alerting checks in the write path, so every alert can be
replayed and explained, by people and by agents, from one log. The finding
of this post is what makes "explained" true. A check's decision is
written into the WAL in the same record as the sample that caused it, and
names that sample. Nothing is changed after it is written: a correction is
a new fact. And a second log, the audit, keeps every decision with its
sample long after retention has deleted the WAL that held them. So "why
did this fire?" is answered by facts that were written when it happened,
not by a query run again today.

## The problem with "why did it fire?"

A TSDB with a rule engine that polls it makes "why did this alert fire?"
hard to answer, because the query the engine ran saw whatever the TSDB
held that second; [part 1](/posts/write-ahead-log-from-scratch/#the-problem)
and [ADR 0001](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0001-wal-is-the-source-of-truth.md)
give the full list. gregoreo's answer, from
[part 1](/posts/write-ahead-log-from-scratch/#why-the-wal-comes-first), is
a WAL that is the only source of truth: the series registry, every check's
state and the decisions are projections rebuilt by replaying it. That is
event sourcing, and its events are the domain's vocabulary, written down
in order.

## One alert, end to end

Here is one alert from a real run of the store with one check,
`cpu_high`: fire when a series with `job="api"` is above 0.9 for two
samples in a row. Four samples of `cpu{host="a", job="api"}` arrive 15
seconds apart: 0.5, 0.95, 0.97 and 0.4. The numbers after `@` are LSNs,
byte positions in the WAL:

```text
@170  ConfigApplied       cpu_high@a5cb19729ae9f42c
@245  SeriesDefined       cpu{host="a", job="api"} is series 1
@283  SampleAppended      0.5
@325  SampleAppended      0.95
@350  SeriesPhaseChanged  OK -> PENDING          cause @325
@420  SampleAppended      0.97
@445  SeriesPhaseChanged  PENDING -> FIRING      cause @420
@498  AlertChanged        OK -> FIRING           cause @420
@543  DeliveryFailing
@674  SampleAppended      0.4
@699  SeriesPhaseChanged  FIRING -> OK           cause @674
@752  AlertChanged        FIRING -> OK           cause @674
```

The third sample is the second in a row above 0.9, so the check fires.
Each decision names the sample that took it: the alert fired at 420, on
0.97, after waiting in PENDING since 325.

![One sample through gregoreo: cpu{host="a"} = 0.97 arrives by remote write; ingest decides, before the write, phase PENDING to FIRING and alert OK to FIRING; one WAL record holds the sample at 420 and both decisions at 445 and 498, each naming 420, synced once; then apply changes the state; audit.log gets both decisions with the sample's value, synced; then the sender gets 204; query and deliver follow audit.log on their own](/images/gregoreo-6/request-flow.svg)

`ingest` asks the series registry what the sample means (a
`SampleAppended`) and each check that observes the series what it would
decide. `cpu_high` answers PENDING to FIRING for the series and OK to
FIRING for the alert. These are tentative: nothing has changed state yet.

The sample and both decisions go into one WAL record, synced once, so a
sample and its decisions are durable together or not at all. Part 1 had
views react only after the sync. State still changes only then, when the
store applies the record, but the decision is now made before the write,
so that it can be in the record. Then both decisions go to `audit.log`
with a readable copy of the sample, and only then does the sender get its
204. `query` and `deliver` read `audit.log` on their own schedule.

The `DeliveryFailing` at 543 is real too: no `ingest` has a notifier yet.
More on that at the end.

## Facts are past-tense domain events

Everything in the WAL is a fact: something that has already happened,
named in the past tense. The code has 14 kinds, among them
`SampleAppended`, `ConfigApplied`, `CheckQuarantined` and the two
decisions. Each is a frozen dataclass in the shared `facts` package, and
each is identified by its LSN. A command ("append this sample") can be
refused, and gregoreo refuses plenty. A fact can't be, and it is never
edited. When something changes, that is a new fact: a check taken out of
service is a `CheckQuarantined`, a notifier that recovers is a
`DeliveryRestored`, a changed config is another `ConfigApplied`. The earlier facts
stay as they were, so the log answers "what did we know at 03:12?" as
well as "what do we know now?".

The domain-driven part is mostly language.
[ADR 0048](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0048-domain-driven-design.md)
rejected a full tactical framework as ceremony and kept one vocabulary,
with the code's exact names: when explaining alerts is the product, a
second name for one idea ("fired" in the API, "triggered" in a doc) is a
bug.

## Decisions are written with their samples

Before [ADR 0049](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0049-decisions-are-facts-in-the-wal.md),
decisions were recomputed on every replay and only the alert-level ones
were copied to the audit. PENDING was recorded nowhere, so nobody could
see how long an alert waited to fire. And if a release changed what
`evaluate` returns, history silently changed with it: the same log, read
by new code, told another story.

The ADR weighed four places for a decision: nowhere (replay is the
record); the audit only (a second source of truth the WAL can't check); a
separate record after the batch (one more sync, and a crash between the
two leaves samples without decisions); or the sample's own record,
decided before the write. It chose the last. Every edge of a series'
lifecycle is recorded, PENDING included.

A decision that is only recomputed is a claim about what today's code
does with old samples. One that is written down is a claim about what
happened, and no release can rewrite it. A start also checks the
recorded decisions since the newest snapshot against what the code
decides, and takes a check that disagrees out of service with a
`CheckQuarantined` fact; the recorded decisions stay.

Every edge is one row of a table: `phases.py` has 13, keyed by (before,
after, cause), and a move that is not in it raises `IllegalTransition`.
So "why did it fire?" becomes "which fact took this edge?", and the answer
is an LSN; [part 9](/posts/gregoreo-state-machines/) is about the tables.

## Facts name their causes

A decision names its sample through `BACK`, a 16-bit distance back from
the decision's own entry: 25 bytes for the phase change at 445, 78 for the
alert change at 498, both pointing at 420. A distance survives being cut
out of its record, as a compacted `.col` stores entries, and a distance of
at least 1 can't point forward, so a cycle can't be written.
[ADR 0067](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0067-facts-form-a-causal-dag.md)
makes this a rule for every fact kind to come: facts form a directed
acyclic graph, one cause per fact. It also says that nothing changes in
the code today: the only edge recorded is a decision's edge to its sample.

## Aggregates decide, and only `apply` changes state

The series registry's split between `record`, which returns the events a
sample would produce and changes no state, and `apply`, "the only place
state changes", is in [part 1](/posts/write-ahead-log-from-scratch/#one-log-many-views),
with why a replay through `apply` pages no one again.
It now holds for every aggregate, checks included: the same `apply` runs
live and at recovery, so a test of `apply` is a test of recovery.

![A restart after a crash: the same apply reads the WAL back; the state moves at the samples, PENDING at 0.95 (325) and FIRING at 0.97 (420), while the recorded decisions at 350, 445 and 498 name those samples; DeliveryFailing at 543 restores the problem, and the state ends as before the crash](/images/gregoreo-6/replay.svg)

## Nothing written is changed

The WAL is only appended to. Each segment's header carries `PREV_HASH`,
the SHA-256 of the previous segment's records
([ADR 0027](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0027-snapshot-at-the-start-of-each-segment.md)),
so a closed segment changed or swapped afterwards no longer matches the
hash its successor carries; the active segment isn't chained yet. Two
things touch old segments, and neither edits a fact: compaction rewrites a closed segment's form into
a `.col` only after proving it lossless
([part 5](/posts/gregoreo-compression/#lossless-proven-before-anything-is-written)),
and retention deletes whole segments.

Replaying from zero would grow with the log, so each segment starts with
a snapshot, and a start reads only
[the hot tail](/posts/gregoreo-compression/#the-hot-tail-stays-a-log);
[part 10](/posts/gregoreo-seg-and-col/#a-col-is-not-a-cache) has the bytes
it saves. While the whole log is retained the snapshot is a projection,
and a full read rebuilds it. After retention deletes the segments behind
it, the snapshot is the only copy of the state they built, and the audit
the only copy of the decisions they held.

## The audit: the log to explain from

Retention deletes WAL segments, and with them the samples that fired an
alert. "Was on-call paged, and why did the alert close?" still needs an
answer afterwards, so
[ADR 0031](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0031-audit-log.md)
adds `audit.log`, append-only, which gregoreo never deletes. It holds
every fact except raw data: the code lists what is out
(`DATA_EVENTS`, which is `SampleAppended` and `SeriesDefined`), so a new
event is audited by default, and a test fails for a type with no encoder.

For explaining an alert, the audit is the more useful of the two logs.
The WAL is the source of truth and holds every fact, raw data included,
and retention cuts it. The audit holds every fact but the raw data, and
outlives retention. A sample that decided something still reaches it,
inside its decision's entry, which names the series by labels and
carries the sample's value: the entry at 420 still says `cpu{host="a", job="api"}` and 0.97 after the
segment holding sample 420 is gone. That is what `gregoreo explain`, the command and page that answer "why
did it fire?", reads, and
why "why did it fire last Tuesday?" or "last year?" has an answer.

Reading on its own costs bytes per entry. In the four-sample run the
audit is 825 bytes and the WAL segment 797: every audit entry repeats its
series' labels, about 115 bytes an edge for labels of 42 bytes, where a
sample in the WAL is 25. In a run this short the audit is the larger
file. What keeps it small is its rate: it grows with edges, and the WAL
with samples. A series scraped every 15
seconds writes 5,760 samples a day; one that fires and resolves once that
day writes five decisions.

Why does every fact go to the WAL first, instead of decisions going
straight to `audit.log`? Because it keeps the write simple. One WAL
record and one sync are the commit point for a sample and every decision
it caused, together
([ADR 0013](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0013-group-commit-one-record-per-batch.md)'s
group commit). With decisions only in the audit, two files would have to
agree at the commit, and a crash between the two writes would leave a
sample without its decision or a decision without its sample.

So the audit is written from the WAL. The store syncs the batch's WAL
record, applies it, then appends the audit entries it made, each carrying
the `SOURCE_LSN` of the WAL record it came from, and only after that
write is synced does the call return and the sender get its 204. The
audit has its own record and its own sync per write ("one write, one
record, one sync", in ADR 0031's words), but it is not part of the
commit. After a crash it may lag the WAL by the last write, never lead
it, and recovery's catch-up fills in what the crash left out, skipping
every entry at or below the audit's last `SOURCE_LSN`. In the run above,
the store was closed and opened again and the audit read back the same
seven entries. Its records carry CRCs and no hashes yet; hash-linked
chunks, like the WAL's segments, are planned.

Today `ingest` writes `audit.log` itself, right after each WAL record,
inside `TenantLog`, and a segment is never deleted before the audit has
reached its end. ADR 0031 first rejected an outside reader for the audit,
because a reader that falls behind loses for good whatever retention
deletes before it gets there. Its amendment decides the audit becomes one
more reader, a separate `audit` process that copies the facts from the
WAL, and pays for it with the same guard moved across processes. The
audit process reports its progress through the ingest port (a Unix-socket
port into `ingest`, not built yet) as a fact,
such as a `SegmentAudited` (the name is provisional), and retention
deletes a segment only after that fact, the way a `.seg` goes only after
its `SegmentCompacted`. A stopped audit therefore holds retention back.
That is decided, not built. It fits the WAL-first rule: one commit point,
and everything else derived from it.

## Derived files, and problems as facts

Part 2's rule that the store is
[one file](/posts/gregoreo-checks-in-the-write-path/#one-file) became one
source of truth with derived files allowed
([ADR 0018](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0018-one-source-of-truth-file-derived-files-allowed.md)):
a file besides the WAL may exist when deleting it loses nothing, the store
can rebuild it from the log, and nothing reads it back as input. The
audit and the series catalog are the two stateful exceptions, approved by
name.

Problems are facts too
([ADR 0038](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0038-problems-are-facts.md)).
A check that raised used to leave a log line and, as in
[part 2](/posts/gregoreo-checks-in-the-write-path/#when-a-check-crashes),
came back after a restart; "no alerts" looked like health. Now a
quarantine is `CheckQuarantined`, obeyed at every later start, a stuck
notifier is `DeliveryFailing`, and its end `DeliveryRestored`. `/status`
and the audit are views of them. Only transitions are facts: a notifier
down for an hour writes one `DeliveryFailing`, not one per batch.

## Processes that never talk

`ingest` is the only process that writes the WAL. Every other process is
a reader of the log's files (the WAL or the audit) that builds its own
derived structure from them: `query`
a read model, `deliver` a journal, `verify` a verdict. They will report
facts back to `ingest` once the ingest port exists; today they only read. A `.col` can be rebuilt only
until its `SegmentCompacted` fact is written; after that it replaces its
`.seg` and is the segment's only copy
([part 10](/posts/gregoreo-seg-and-col/#a-col-is-not-a-cache) has the
detail). Each process is a bounded context with its own model, sharing only the
facts' language and formats.
[ADR 0032](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0032-serve-and-query-are-separate-processes.md)
rejected a log per process (no single order, so "acknowledged before the
escalation?" would mean merging logs and clocks) and several writers to
one WAL (agreeing on LSNs is consensus on one machine).

`tests/test_architecture.py` holds the rules
([part 8](/posts/gregoreo-guardrails/#architecture-tests) is about such
tests): a process imports only `facts` and itself, and outside `ingest`
every call that opens the log passes `read_only=True`. Today `query`
serves `gregoreo explain` and a page from the audit, `deliver` journals
alert transitions from it, and `verify` reads the whole retained log.

## One writer, many readers: scaling around the constraint

One writer per log sounds like the opposite of scaling. It scales well,
as long as the design scales around the writer rather than through it.
The steps are roughly Goldratt's theory of constraints: name the
constraint, keep everything else off it, pace the rest to it, and raise
it only when nothing else is left.

![One writer, many readers: three requests reach the writer thread and become one batch, one WAL record and one sync, then one audit write; query follows audit.log, deliver follows audit.log, and verify reads every segment, each at its own position, read-only, with no lock and no request to ingest](/images/gregoreo-6/one-writer.svg)

The constraint is the writer of one log. In `ingest` one thread calls the
store, so the store itself takes no lock; the only contended point is the
queue that hands requests to that thread. Every fact gets its place in
one total order, the LSN, and that order is what makes replay
deterministic. Martin Thompson called this the
[single writer principle](https://mechanical-sympathy.blogspot.com/2011/09/single-writer-principle.html):
data "owned by a single execution context for all mutations". The price
is one core, the sync, and an order that exists only inside one log.

Everything that can move off the writer does. Each HTTP request is
decoded on its own thread. A segment's compaction is built in a spawned
child; the writer thread writes the result in slices between batches and
commits it with a `SegmentCompacted` fact
([part 5](/posts/gregoreo-compression/#built-in-a-child-committed-by-a-fact)).
Charts and explanations run in `query`. Only the delivery round, which
writes `DeliveryFailing`, still runs inside `ingest`.

The readers need nothing from the writer. The WAL and the audit are
append-only, and a record's CRC tells a complete record from one being
written, so `query`, `deliver` and `verify` read by offset, take no lock
and send `ingest` no request; a reader that sees damage believes it only
on a second look. Adding a reader is starting a process. SQLite's
[WAL mode](https://www.sqlite.org/wal.html) makes the same trade: readers and the writer don't block each other, but
"there can only be one writer at a time". What reading costs in freshness
is in [part 10](/posts/gregoreo-seg-and-col/#what-the-split-costs).

What can't move off the writer is paced to it: requests queue, merge into
one batch ([part 2](/posts/gregoreo-checks-in-the-write-path/#group-commit-one-sync-per-scrape)'s
group commit), and a full queue answers 503, which
[part 3](/posts/gregoreo-remote-write/#one-writer-thread-and-a-fail-stop-that-has-to-finish)
shows is safe. The writer never drops a write silently. It pushes back.

Raising the constraint means more logs. One `ingest` serves one tenant
and one data directory, and the plan in
[ADR 0020](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0020-sharding-kubernetes-native-operator.md)
and its amendment of 2026-12-17 is many small shards, each a full
gregoreo with its own WAL, writer and order, as in a Kafka partition,
where "[all writes go to the leader of the partition](https://kafka.apache.org/39/design/design/)".
A shard's processes share one volume and will talk over Unix domain
sockets, so they run on one host.

A check over several shards ("the API is down in every region") needs one
order across them. The amendment's answer is an aggregating shard: a fact
that crosses logs is reported into another single-writer log and written
there as a new fact with its provenance (the source shard and LSN), so
every decision still has one order and can still be traced to its
source. The ADR rejected a global query at evaluation time, which brings
polling back, and a shared global store, which would be a second writer.
None of this is built; gregoreo runs as one shard today.

## What is not built, and what it costs

The `DeliveryFailing` at 543 is the most visible gap. Since
[part 2](/posts/gregoreo-checks-in-the-write-path/#delivering-decisions-at-least-once),
delivery has started to move out of `ingest`, and the record of who was
told has not come back into the WAL yet. `ingest`'s notifier is `Refusing`: it
raises, so every alert stays pending and `/status` says
`delivery_failing`. `deliver` journals the same alert from the audit but
can't report `Delivered` back: the ingest port over Unix domain sockets
doesn't exist, and there is no `AF_UNIX` in the package.
[ADR 0065](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0065-one-directory-per-process.md)
records it as "the gap, said plainly". Also not built: `compact` as its
own process, the audit as its own process and as hash-linked chunks (a
start still reads the whole audit, which grows without bound), sharding,
and every cause beyond a decision's sample.

The costs stay after all of that is built. A check decides before the
write, and `apply` runs it again after the sync. A write that decided
something pays a second synced record, in `audit.log`, before its 204.
Each edge costs bytes in both logs, PENDING included: 53 bytes in the
`.seg` for a phase change of `cpu_high`, and 2.5 to 5.5 bytes in a `.col`
against about 1.1 for a sample. Once about 0.85% of samples are edges,
the audit grows faster than the compacted data, and ADR 0049 makes a way
to keep old audit entries compact (retention or summarising) a
requirement of the chunked audit. A unit of a sample and its decisions
must fit in one 64 KiB record, so a new series with very long labels that
fires on its first sample is refused. Every fact goes through one writer.
And every change of the domain updates the glossary, the event storm and
an ADR in the same commit.

That is a lot of ceremony for four samples. It pays when someone asks why
an alert fired at 03:12 last Tuesday, or last year. The audit still holds
the edge, the sample that took it and its value, written when it was
decided and never changed since.
