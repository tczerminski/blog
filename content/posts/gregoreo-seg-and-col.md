+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 10: Two Layouts for One Log, and Why Reads Live in Another Process"
date = "2027-02-08T09:00:00+01:00"
description = "Part 10 of gregoreo: why one segment of the log has two layouts, a .seg in arrival order and a .col by series, what each one is bad at, and why the reads live in another process that shares only the files."
tags = [
    "databases",
    "storage",
    "cqrs",
    "monitoring",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 10 explains why one segment of the log has two layouts, a `.seg` in
arrival order for the writer and a `.col` by series for readers, and why
the reads live in a separate `query` process that shares only the files. A
closed segment takes 22 times fewer bytes as a `.col`, and a start that
checks older segments without reading them read 2,207,089 bytes with 40
closed 1 MiB segments, where it had read 84,579,758.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Where every claim and number comes from. gregoreo repository; "audit-fixes"
is the unmerged worktree .worktrees/audit-fixes (HEAD 7c51445 when revised;
the claims checked hold there and at a1e7bee), "master" is origin/master
(b0efcec). Every ADR linked below exists on master; where only audit-fixes
has a statement, it is described and not linked.

- Record frame CHECKSUM u32 | LEN u32 | LSN u64 | TYPE u8, 17 bytes, LSN =
  byte offset, CRC seeded with LSN and type, 64 KiB payload cap: ADR 0002,
  wal.py (_HEADER "<IIQB", _SEED, MAX_PAYLOAD_SIZE = 1 << 16). Explained in
  part 1, "The record format"; this post links it.
- One write per record, then fdatasync before append returns; at most the
  last record torn; invalid record with a valid one after it = corruption,
  refuse to start; else cut: ADR 0003, wal.py append/recover/_refuse_unless_torn.
  Part 1, "Recovery: a torn write or corruption?", owns the rule.
  Linux only, fdatasync (part 1 used F_FULLFSYNC on macOS): ADR 0052,
  wal.py SYNC_METHOD.
- Group commit: one EVENTS record (type 3) per batch, one CRC, one sync; a
  batch over 64 KiB of payload (about 2,600 entries of 25 bytes) cut between
  samples into several records, each synced; an event's LSN is its entry's
  offset; several records per sync rejected (out-of-order persistence breaks
  the torn-tail rule): ADR 0013, wal.py comment in append, event_log.py
  pack_events. Part 2, "Group commit: one sync per scrape", owns it.
- When a check decides: tentatively before the write, the decision in the
  same EVENTS record as its sample; after the record is durable, apply
  decides again and the two are compared: ADR 0049, option 4 (chosen).
  Part 6 owns it.
- Sample entry 25 bytes: TYPE u8 + SERIES_ID u64 | TIMESTAMP u64 | VALUE f64
  (event_log.py _SAMPLE "<QQd" plus _U8). Part 1's record per sample was 41
  bytes (part 1, "Recovery", the sample record).
- Segments wal/<first LSN, 20 digits>.seg, 64 MiB default (config.py
  DEFAULT_SEGMENT_SIZE), retention deletes the oldest: ADR 0025; part 5
  "Twenty-five bytes is right for writing and wrong for keeping" explains it.
  Series catalog series.<lsn>.catalog: ADR 0025.
- Segment frame SEGMENT_HEADER (LOG_ID 16 | START u64 | PREV_HASH 32),
  SNAPSHOT*, SNAPSHOT_END, then events; PREV_HASH = SHA-256 over the previous
  segment's records: ADR 0027.
- Figure wal-record: scripts/gregoreo-10/probe.py run 2026-12-20 in the dev
  container of the audit-fixes worktree (docker compose --profile dev run
  --rm -T dev uv run --locked python -, no volume flags): open_tenant_store
  over a DiskMedium, two append_batch calls of three samples (no HTTP,
  protobuf or snappy: a stand-in for a small remote-write request); the
  second is the EVENTS record at LSN 377, header bytes "9e 81 eb 9c 4b 00 00
  00 79 01 00 00 00 00 00 00 03", 75-byte payload, sample LSNs 394, 419,
  444; file 469 bytes. The crash is simulated: append_batch returned (the
  sync did return), the store was closed, the file truncated to 459 bytes,
  the store opened again, the file is then 377 bytes (data.json a_torn).
  The first record's bytes (SEGMENT_HEADER) change every run (random
  LOG_ID); the figure does not show them.
- .seg/.col layouts and why: ADR 0040 Context ("right for writing ... and
  wrong for the two readers to come"), "The .col is a record file", "Packed
  records", "Who builds", "Recovery: the fact decides", "The hot tail";
  compacted.py module docstring and constants (FORMAT_VERSION = 1,
  MAX_BLOCK_SAMPLES = 4096, COL_RECORD_TARGET = MAX_PAYLOAD_SIZE). The
  record file, the child, the proof, the slices and the hot tail are
  explained in part 5 ("A .col is a record file...", "Built in a child...",
  "Lossless...", "The hot tail stays a log"); this post links them.
- "A .col replaces its .seg; it is not a second source of truth ... once
  committed the segment's only copy": ADR 0040. A start refuses a segment
  missing, extra, of another size or of the other form (exit 65), checked
  against the manifest (glossary: "Manifest", Snapshot.manifest): ADR 0042
  "The local start" step 3. A .col without its fact beside its .seg is
  unfinished work and recovery deletes it; "a .col with no .seg and no fact
  is what no crash of ours leaves, and is refused": ADR 0040.
- A start reads "the catalog, the hot tail and the audit"; audit.log "grows
  with the log's lifetime, not with the TTL"; "Opens are still O(N)": ADR
  0042, Consequences, Not in scope, Limits. Bytes read 84,579,758 ->
  2,207,089 at 40 closed 1 MiB segments (.seg only): ADR 0042
  Measurements. "A start before this change expanded every .col, so with
  compacted segments 'before' would be slower: the gap shown is a lower
  bound" (time, not bytes): ADR 0042 Limits.
- Figure compaction-columns: same probe, 60 batches of the same 3 series into
  2 KiB segments; the oldest closed .seg (2,309 bytes, 3 head records + 22
  EVENTS records, 66 samples) built with compacted.build_from_path, what the
  compaction child runs: .col 751 bytes; records COL_HEADER 97, SEGMENT_HEADER
  56, SNAPSHOT 63, SNAPSHOT_END 0, COL_BLOCK 145, COL_RECORDS 72, COL_FRAME 28,
  COL_INDEX 93, COL_END 44 payload bytes (+17 each); blocks 50, 53, 42 bytes
  at record offset 284; 22 samples each over 315 s. Too small to say anything
  about compression; part 5 has the real numbers.
- Prior art, opened 2026-12-20: P. O'Neil, E. Cheng, D. Gawlick, E. O'Neil,
  "The Log-Structured Merge-Tree (LSM-Tree)", Acta Informatica 1996,
  https://www.cs.umb.edu/~poneil/lsmtree.pdf, abstract: "an algorithm that
  defers and batches index changes, cascading the changes from a
  memory-based component through one or more disk components". Prometheus,
  "Storage", https://prometheus.io/docs/prometheus/latest/storage/:
  "Ingested samples are grouped into two-hour blocks", "The current block
  for incoming samples is kept in memory and is not fully persisted. It is
  secured against crashes by a write-ahead log (WAL) that can be replayed
  when the Prometheus server restarts", "Write-ahead log files are stored in
  the wal directory in 128MB segments", each block "a chunks subdirectory"
  and "an index file".
- CQRS: the word is this post's reading of ADR 0032 and ADR 0045; it appears
  nowhere in the gregoreo repository (grep -ri cqrs docs gregoreo AGENTS.md
  README.md, empty). Read model memory "is derived and rebuilt at every
  start": ADR 0032 amendment 2026-12-14. query folds audit.log into a
  ShardView: ADR 0045 "The state: a fold over the audit".
- Two processes, separate SLAs, reasons (GIL, heavy query delays alerts,
  different promises), reader needs no lock and no request to ingest:
  ADR 0032 Context/Decision. Memory target O(series + checks), query grows
  with range and step, "two different curves": ADR 0032 amendment 2026-12-13
  (master). "The PromQL engine, the Prometheus query API and cold storage
  behind the port are still planned": ADR 0032 amendment 2026-12-14;
  gregoreo/query/README.md "Planned: the Prometheus query API for Grafana".
  No query_range and no 429 under gregoreo/query.
- ingest's held samples: master's ADR 0032 "Two things use them.
  read_series is the read path still living in this process ... The other
  is writing: a resent batch is accepted as duplicates"; "Whether a resent
  batch of several scrapes must stay idempotent, and how, is open". The
  decision that the samples stay on disk (2026-12-13) is in audit-fixes'
  copy only; described, not linked.
- query: read-only DiskMedium, no lock, poller pauses POLL_INTERVAL_S = 0.2
  after each tick (live_shard.py run: self._halt.wait(interval) after each
  tick; a tick's length is not bounded), LogFollower follows the active
  segment and catalog, reads .seg whole and .col by its block index;
  SeriesCache holds the hot tail (16 bytes a sample, about 82 MiB for two
  64 MiB segments at 1000 scraped series), older segments in an LRU
  (--cache-bytes, 256 MiB default; it keeps "a .col's block index and the
  blocks a window reached"); "Eviction never changes an answer"; LogSeries,
  the fresh read, is the cache's oracle in tests: ADR 0045 "Following the
  files", "The series cache". Option B (endpoints in ingest) rejected: ADR
  0045 Options. "A read side never reaches into the write side's memory":
  AGENTS.md (master and audit-fixes).
- Staleness: no bound and no measurement. ADR 0045 Consequences: "query
  folds the whole audit at start ... answers are served meanwhile, true as
  of their lsn, with caught_up false"; "A refold of the series cache ...
  runs inside its poll". /api/shard carries reader.caught_up and the page
  reads it (fragments.py).
- ingest does two things with a .col (the start's check needs only the
  manifest; retention's skim reads the format): ADR 0032; AGENTS.md "two
  allow-listed exceptions" until compact is its own process (planned, ADR
  0032 amendment).
- Bytes per sample: .seg 25.11, .col 1.135, 8 MiB segments, real
  Prometheus + node_exporter at 1 s: ADR 0040 Measurements; part 5 owns it.
- Syncs per roll 13 to 15 at 8 MiB segments, Linux container, fdatasync,
  2026-12-20: ADR 0040 on audit-fixes only (master's copy has the macOS run,
  13 to 14); part 5 gives it.
- A disk limit counts a .col being written; a segment takes up to both for
  the length of a job: ADR 0040 Consequences.
- Formats are contracts, versioned, unknown version refused: AGENTS.md,
  gregoreo/facts/docs/formats.md.
- The next .col change: decided 2026-12-20, not built, no ADR yet: one zstd
  frame over a group of series' blocks. ADR 0040 "The codec": zstd "per
  block, so a reader decodes one series without its neighbours"; "a
  selective read reads one record by its offset". Numbers:
  scripts/gregoreo-10/group_zstd.py, run 2026-12-20 in the dev container of
  audit-fixes, on the committed corpora bench/corpus/node-15s.jsonl.zst and
  node-1s.jsonl.zst. Full output:
    node-15s: 641 series, 2620408 samples, distinct ts columns 1
      today            1.040 B/sample
      B shared column  0.483
      C zstd group 8   0.550
      C zstd group 64  0.479
      C zstd group 641 0.468
      D dict  16 KiB    0.492  (dict 16384 B)
      D dict  64 KiB    0.502  (dict 65536 B)
    node-1s: 641 series, 2620408 samples, distinct ts columns 1
      today            0.937 B/sample
      B shared column  0.418
      C zstd group 8   0.482
      C zstd group 64  0.414
      C zstd group 641 0.404
      D dict  16 KiB    0.428  (dict 16384 B)
      D dict  64 KiB    0.435  (dict 65536 B)
  Streams only (count, timestamps, values): no block head, index or
  segment head; 1.040 against part 5's 1.043 is the 12-byte block head; a
  whole .col is 1.050 (ADR 0041). One scrape target, one timestamp column:
  a best case. VictoriaMetrics 0.459 (0.495 with indexdb) and 2.1 to 2.3
  times: part 5. Part 5's candidate, a shared column, 0.483 ("B shared
  column" above; part 5 uses this value, its own arithmetic gave 0.482). A group of 64 is about 64 x 4,088 x 0.479 = 125 KB
  compressed, more than one 64 KiB record; decompressed size per group and
  the read cost not measured.
- Readers of a .col: query and explain; gregoreo verify (every block); the
  builder's proof (expand, in the child); ingest's TenantLog.read_series and
  replay below the hot tail ("Today only the writer thread reads", ADR
  0042); retention's skim (index and streams, no blocks). Checks never read
  a .col (ADR 0040, "The hot tail").
- AI agents: all 45 commits that touched wal.py, compacted.py or
  column_codec.py (both package paths, --follow) carry "Co-Authored-By:
  Claude Opus 5.5" (git log, audit-fixes, 2026-12-20). Reviews of those
  commits are not claimed here; part 4 covers the process.
- Python timings are not published (ADR 0046); only bytes, counts and sizes.

Figures in static/images/gregoreo-10/ (each with -dark), generated by
scripts/gregoreo-10/gen.py from scripts/gregoreo-10/data.json (probe.py's
output). 400 units wide, no text under 14 units (about 11 px in the 311 px
column of a 375 px viewport). wal-record and compaction-columns play once
(six steps, 0.8 s each, last frame kept); each step fades in and its
outline lights while it is current; reduced motion and renderers without
CSS animation show the last frame. Final frames checked with rsvg-convert.
cqrs is static.
-->

# Gregoreo, part 10: Two Layouts for One Log, and Why Reads Live in Another Process

[Part 1](/posts/write-ahead-log-from-scratch/) built gregoreo's write-ahead
log, and [part 5](/posts/gregoreo-compression/) compressed its closed
segments from 25 bytes a sample to about one. This part says why there are
two forms at all, and why the process that reads them is not the one that
writes.

A segment of the log starts as a `.seg`:
records in arrival order, every series interleaved, the layout the writer
needs. Once it is old it is rewritten as a `.col`: one block per series,
with an index, the layout a reader needs. The `.col` is still the write
side's file and the segment's only copy, so it follows the writer's rules.
The read model, what can be thrown away and rebuilt, is the memory of
another process, `query`, which follows the files.

Two layouts for one log is old news. An LSM tree, in O'Neil and others'
[1996 paper](https://www.cs.umb.edu/~poneil/lsmtree.pdf), "defers and
batches index changes, cascading the changes from a memory-based
component through one or more disk components". Prometheus
[keeps](https://prometheus.io/docs/prometheus/latest/storage/) the current
block of incoming samples in memory, "secured against crashes by a
write-ahead log", and stores samples as two-hour blocks, each with chunks
and an index. In both, the log and the store are two separate things, and
in Prometheus both live in one process. gregoreo differs in
two ways. The columnar form replaces the log segment and keeps every LSN
in it, so there is one log in two forms and not a log plus a store. And the
reader of both forms is another process that shares nothing with the
writer but the files. The two layouts follow from what a write and a read
need from a file; the two processes have reasons of their own.

## What a write needs

The write side has one promise to keep: once `ingest` answers OK, the
samples survive a crash. Alerting adds a second: a check's decision on a
sample is durable with the sample, before the OK
([part 6](/posts/gregoreo-log-at-the-heart/#decisions-are-written-with-their-samples) explains how).
Everything about the `.seg` follows from those two.

A `.seg` is a sequence of the records from
[part 1](/posts/write-ahead-log-from-scratch/#the-record-format), each with
a 17-byte header and a payload of at most 64 KiB. A batch of samples is
one `EVENTS` record: one write, one `fdatasync` (gregoreo has been
Linux-only since part 1's macOS `F_FULLFSYNC`), then the answer. A batch
larger than 64 KiB, about 2,600 samples, is cut between samples into
several records, each synced. Inside a record every sample is a 25-byte
entry (a type byte, the series id, the timestamp, the value), where part
1's record per sample was 41, and its LSN is the offset of that entry.
Here is a batch of three samples, what a small remote-write request
becomes, written through gregoreo's store:

![A batch of three samples becomes one EVENTS record at LSN 377: a 17-byte header (CRC, length 75, LSN 377, type 3) and three 25-byte sample entries at LSNs 394, 419 and 444, written and synced once. A power cut is simulated by cutting the file 10 bytes short; recovery finds nothing valid after the record and cuts the file back to 377 bytes](/images/gregoreo-10/wal-record.svg)

One record per batch is
[part 2's group commit](/posts/gregoreo-checks-in-the-write-path/#group-commit-one-sync-per-scrape),
and [part 1](/posts/write-ahead-log-from-scratch/#recovery-a-torn-write-or-corruption)
explains the rule it protects: only the last record can be torn, so an
invalid record with nothing valid after it is cut, and anything else is
corruption. In the figure, I cut ten bytes off the file to stand in for a
power cut during that write; the next start found the record at 377
incomplete, nothing after it, and cut the file back to 377 bytes. The cut
was made after `append_batch` had returned, so the record had been
acknowledged. Recovery can't tell that from a record whose sync never
returned, and treats both as torn. That is the rule's limit: it assumes
that what reached the disk stays there.

The log is a directory of such segments, 64 MiB each by default, which
retention deletes oldest first (part 5
[explains why](/posts/gregoreo-compression/#twenty-five-bytes-is-right-for-writing-and-wrong-for-keeping)).
Each segment begins with a header (the log's id, its start, a SHA-256 of
the previous segment's records) and a snapshot of the state a restart
needs
([ADR 0027](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0027-snapshot-at-the-start-of-each-segment.md)).
Series definitions also go to the series catalog, `series.<lsn>.catalog`,
so a sample can still be read after the segment that defined its series is
gone
([ADR 0025](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0025-segments-and-series-catalog.md)).

All of this is good for writing: appends only, one sync per batch, at
most one torn record after a crash. Checks never need old samples either:
they keep a summary of what they've seen and decide on the next sample.

## What the `.seg` is bad at

Reading. A dashboard asks for a few series over a time range. In a `.seg`
those samples are spread through every record, between every other series
of the tenant, so the reader decodes the whole file to find them, and the
disk holds 25 bytes a sample for as long as the data is kept. ADR 0040 puts it
plainly: the layout is "right for writing ... and for replay ... and wrong
for the two readers to come".

The obvious fix is to make the one file better for reading. Every version
of that I can think of costs the write side something it can't give:

* Sort samples by series inside a record, and nothing is grouped: a scrape
  holds one sample per series. Putting a series' samples together needs
  many batches, so either acknowledged samples wait in memory before they
  reach the disk, or what was written is rewritten later.
* Keep a per-series index next to the log, updated on every append, and
  every batch pays a second write that recovery must keep in step with the
  first.
* Compress the samples as they arrive, and a torn record takes a whole
  compressed block with it, and the LSN of a sample stops being the offset
  of its bytes.

A column store's codec needs many samples of one series together; a log
needs each batch on disk the moment it arrives. They want the same bytes in
opposite orders. Rewriting later is the option gregoreo took, once a
segment is closed.

## What a read needs: the `.col`

So a segment gets a second form once it is old enough. Part 5 described
the `.col`'s codec byte by byte; here is the file around it:

![Compaction of a real closed segment of three series: 66 samples interleaved in arrival order across 22 EVENTS records (2,309 bytes) are grouped by series, encoded as three blocks of 50, 53 and 42 bytes packed into one COL_BLOCK record, and written as a 751-byte .col whose index gives each block's series, sample count, value range and place](/images/gregoreo-10/compaction-columns.svg)

That is a tiny real segment, three series and 22 scrapes, run through the
same builder `ingest`'s compaction child runs. It is far too small to say
anything about compression (part 5 has the real numbers); it shows the
shape. A block holds one series' samples, up to 4,096 of them, timestamps
and values in two columns. Blocks are packed into records of up to 64 KiB.
After them come the segment's other records (definitions, facts), the way
its batches were grouped, and an index with one entry per block: series,
count, time range, value range, and where the block is. The last record,
`COL_END`, has a fixed size, so a reader finds it at the file's end without
reading anything else, follows it to the index, and reads only the blocks
whose series and time range it wants.

The rest is the writer's terms, and part 5 has them: the `.col` is
[an ordinary record file](/posts/gregoreo-compression/#a-col-is-a-record-file-and-syncs-scale-with-bytes)
under the WAL's CRC and 64 KiB cap, it is
[built in a child and committed by a fact](/posts/gregoreo-compression/#built-in-a-child-committed-by-a-fact)
after the child has
[proved it lossless](/posts/gregoreo-compression/#lossless-proven-before-anything-is-written),
and the two newest segments,
[the hot tail](/posts/gregoreo-compression/#the-hot-tail-stays-a-log),
stay `.seg` so that alerting never decodes a `.col`.

## A `.col` is not a cache

It's tempting to call the `.col` a derived file, the kind
[part 6](/posts/gregoreo-log-at-the-heart/#derived-files-and-problems-as-facts)
allows beside the log: built from the log, laid out for readers. It isn't.
Part 5 gives the commit order; this part draws the consequence for what
can be thrown away.

Once `SegmentCompacted` is durable, the `.seg` is deleted, and the `.col`
is that segment's only copy. ADR 0040 says so: "A `.col` replaces its
`.seg`; it is not a second source of truth", it is the same segment in
another form. Delete a committed `.col` and the data is gone, and the next
start refuses the log. A start reads the catalog, the hot tail and the
audit log, and checks every older segment against the manifest in the
active segment's snapshot by name, form and size, without reading it
([ADR 0042](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0042-local-recovery.md)).
A segment that is missing, of the other form or of another size is
corruption. Only an uncommitted `.col`, which recovery deletes, is
disposable
([part 5](/posts/gregoreo-compression/#built-in-a-child-committed-by-a-fact)
gives the rule).

So the `.col` is the write side's storage, laid out for the read side. The
read model, the thing you can delete and rebuild, lives somewhere else.

## Where the read side lives

The read side is a separate process, `gregoreo query`
([ADR 0032](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0032-serve-and-query-are-separate-processes.md),
[ADR 0045](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0045-query-process-and-explain.md)).
It opens every file read-only and sends no request to `ingest`; it needs no
lock, for the reasons
[part 6](/posts/gregoreo-log-at-the-heart/#one-writer-many-readers-scaling-around-the-constraint)
gives. A poller follows the active segment and the catalog, pausing 200 ms
between polls; older segments are read on demand, a `.seg` whole and a
`.col` by its block index. What it reads goes into a series cache: the hot
tail always in memory, older segments in an LRU of 256 MiB by default.
Evicting something never changes an answer, because it is read again from
its file when asked for.
The poller also folds `audit.log` into a view of the shard: checks, alert
episodes, deliveries. Those two, the series cache and the view, are the
read model: memory only, rebuilt from the files at every start.

Today `query` serves the explain page, its JSON API, charts and a live
stream. The Prometheus query API, with range queries for Grafana, is the
main reason for the split, and it is planned, not built.

![The write side, ingest, takes remote write, decides every check and appends one synced record per batch. The read side, query, reads the same files read-only, pausing 200 ms between polls, into a series cache and a view of the audit; it serves explain pages and charts today, and the Prometheus query API is planned. Between them is the log on disk: older segments as .col columns at about 1 byte a sample, the hot tail of two .seg files at 25. A write is visible to query at the next poll after ingest says OK; nothing bounds that delay today, and alerts do not wait for it](/images/gregoreo-10/cqrs.svg)

I read this as CQRS (command query responsibility segregation), with
qualifications; the project's documents don't use the word. Commands go
through one model, `ingest`'s registry and check state and the log, and
queries through another that is derived, disposable and rebuilt at every
start. CQRS separates models, not processes: the process split is
gregoreo's choice on top. And for history the read side has no store of
its own: a cold read decodes the write side's `.col` and caches the
result. That makes it CQRS over shared storage, closer to followers of a
log than to a separately stored read database.

ADR 0032 gives the reasons for another process rather than another
thread, with the query API to come in mind. The weakest is the GIL,
specific to the Python reference: a range query over thirty days would hold
the interpreter while it decodes, and `append_batch`, and with it every
check, would wait.

The second outlives Python: the two sides promise different things, and
ADR 0032 sets them separate SLAs as targets. `ingest` must never lose an
acknowledged write and is measured from sample to decision. `query` may be
a little stale and may refuse a heavy query. One process would need one
SLA for both, and a query that runs out of memory would take alerting down
with it.

The third is memory. The target for `ingest` is what deciding the next
sample needs (each series' state, each check's state, the newest sample per
series), which grows with the number of series and checks and has no term
for history. A range query's memory grows with the range and step it is
asked for. ADR 0032 calls these "two different curves", easier to budget
as two processes with their own limits. Today `ingest`
still keeps the hot tail's samples in memory, for the read path that is
moving to `query` and to recognize a resent batch as duplicates
([part 3](/posts/gregoreo-remote-write/#a-resend-must-change-nothing)).
ADR 0032's direction is an `ingest` with no samples in memory; how a
resend is then recognized is open.

`query` could have been endpoints in `ingest`, where the state already is
in memory; ADR 0045 rejected that, because every page view would compete
with alerting, and a rule in the project's agent instructions keeps it
out: "A read side never reaches into the write side's memory." Everything
`query` knows comes from the files, which also makes it testable: tests
check the cache against a fresh read of the same files, `LogSeries`.

The `.seg` is shaped by the writer alone and the cache by the readers
alone. The `.col` is the compromise: a layout for readers under the
writer's rules (a record file, one sync per record, every LSN kept).

## What the split costs

The split has five costs.

Staleness. A sample is in the log when `ingest` says OK, and in `query`'s
cache at the next poll that reads it. Nothing on the alerting path waits
for that: checks decide in `ingest`, before the OK. At best a dashboard is
one poll behind; the poller pauses 200 ms between polls. Nothing bounds or
measures that today: the first fold of the audit at a start and a refold
after retention take as long as they take, and the answers meanwhile
carry `caught_up: false`, which the page shows. ADR 0032 asks for a bound;
there isn't one yet.

Disk. The hot tail stays at 25 bytes a sample, up to 128 MiB at the
default segment size, so the newest data is the most expensive. While a `.col` is being written, it sits beside its `.seg`,
and a disk limit counts both, so a roll during a compaction can delete one
segment more than it otherwise would.

Two formats. The `.col` has a version of its own (`FORMAT_VERSION`, 1),
and its 64 KiB record size is part of the format, not a setting: change it
and every existing `.col` needs a migration or a reader of its own.

Compaction work. The write side pays for the read side's layout: the
writer thread appends each `.col` itself, one sync per 64 KiB record, 13
to 15 a roll in
[part 5's measurement](/posts/gregoreo-compression/#a-col-is-a-record-file-and-syncs-scale-with-bytes).

Memory on the read side. The series cache's hot tail costs 16 bytes a
sample, plus about 344 bytes per series per segment. Two full 64 MiB
segments hold about 5.3 million samples at 25 bytes each, so at 1,000
scraped series that is about 82 MiB, kept so that a chart is answered
from memory.

## What it buys

The numbers that pay for it are bytes: a closed segment of real
node_exporter data takes 22 times fewer as a `.col` than as a `.seg`
([part 5](/posts/gregoreo-compression/#2511-bytes-became-1135)).
Everything outside the hot tail is at about that size, which is most of
what a tenant keeps.

The start pays less too. Because older segments are checked by name, form
and size without being read, a start reads the hot tail and stays flat in
the amount of WAL kept: with 40 closed 1 MiB segments it read 84,579,758
bytes before that change and 2,207,089 after (ADR 0042). The audit log is
still read whole at every start, and it grows with the log's life; that is
a known cost.

And each side stays simple. The write path has no per-series index of
samples, no buffering and no compression; its recovery of the active
segment is still part 1's scan and torn-tail rule. The read path has an
index, blocks, an LRU and a cache, and none of it can delay an alert,
because none of it runs in the process that decides.

## The next `.col`, decided and not built

[Part 5 ended on the gap](/posts/gregoreo-compression/#the-gap-is-timestamps)
to VictoriaMetrics: on the same samples, gregoreo takes 2.1 to 2.3 times
its bytes, and the timestamps alone cost more than everything
VictoriaMetrics stores. Since then the next format change has been
decided, but nothing of it is built and it has no ADR yet: one zstd frame
over a group of series' blocks, rather than one per block, so the
compressor sees the timestamp columns many series share. It replaces part
5's candidate, a timestamp column stored once.

The numbers come from a script in this blog's repository,
`scripts/gregoreo-10/group_zstd.py`, run in gregoreo's dev container on the same committed 15 s corpus as part 5, with the series in the
corpus' label order and the first 4,088 samples of each. Today's blocks
take 1.040 bytes a sample (1.043 in part 5, which counts each block's
12-byte head). One frame over groups of 64 series takes 0.479; one frame
over all 641, 0.468. VictoriaMetrics stores the same samples in 0.459, or
0.495 with its index. The group frame does slightly better than part 5's
shared column (0.483, measured in the same script) and needs no logic to find which
series share one.

Those are best cases. The script compresses block streams only, with no
block head, no index and no segment head, so a grouped `.col` will be about
0.01 above them, while VictoriaMetrics' figure is its whole storage. And
the corpus comes from one scrape target: all 641 series share a single
timestamp column, which is exactly what a group frame exploits.

The cost lands on the read side, and it undoes a choice ADR 0040 made on
purpose: zstd "per block, so a reader decodes one series without its
neighbours". To read one series, a reader decompresses the whole group's
frame. A group of 64 is about 125 KB compressed, more than one 64 KiB
record, so a frame spans records and a selective read no longer reads one
record by its offset. The decompressed size per group and the read cost
are not measured. The trade is acceptable because checks never read a
`.col`; its readers (`query`, `gregoreo verify`, the builder's proof,
retention, `ingest`'s replay below the hot tail) are all off the path from
a sample to its decision. A dashboard tends to read a group's series
together, and the intent is that the series cache keeps what it
decompressed, so one decompression serves many series; today it keeps a
`.col`'s index and the blocks a window reached.

## Open questions

* How large should a group be, and grouped by what: label order, as
  measured, or the scrape target, which is what shares a timestamp column?
  And what does a read of one series cost then?
* What bound on `query`'s staleness can be promised, and how is it
  measured?
* `compact` is planned as its own process, with `ingest` still the only
  writer of the log. Until then `ingest` does two things with a `.col`
  that it shouldn't need the format for.
* Cold storage will move closed `.col` files to object storage, with only
  the hot tail local. A start already reads no WAL older than that; the
  first read of a cold segment is where it will be checked.

The decisions are in
[ADR 0013, group commit](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0013-group-commit-one-record-per-batch.md),
[ADR 0025, segments and the catalog](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0025-segments-and-series-catalog.md),
[ADR 0032, separate processes](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0032-serve-and-query-are-separate-processes.md),
[ADR 0040, compacted segments](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0040-compacted-segments.md),
[ADR 0042, local recovery](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0042-local-recovery.md)
and
[ADR 0045, the query process](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0045-query-process-and-explain.md).

Code is on [GitHub](https://github.com/tczerminski/gregoreo).
