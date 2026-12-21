+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 5: From 25 Bytes a Sample to One, and Why Timestamps Are Half of It"
date = "2027-01-04T09:00:00+01:00"
description = "Part 5 of gregoreo: closed WAL segments compacted into a lossless columnar .col file (25.11 to 1.135 bytes a sample), a committed corpus to compare it with VictoriaMetrics on the same samples, and the measurement that says the gap is timestamps, not value precision."
tags = [
    "databases",
    "storage",
    "compression",
    "monitoring",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 5 compacts closed segments of the log into a lossless columnar `.col`,
from 25.11 bytes a sample to 1.135 on real node_exporter data, and compares
it with VictoriaMetrics on the same committed samples. gregoreo takes 2.1 to
2.3 times VictoriaMetrics' bytes, and the gap is timestamps: they alone take
0.535 bytes a sample at 15 s, more than VictoriaMetrics' whole storage at
0.459.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Where every number comes from (gregoreo repo, master; all ADRs also checked
in the audit-fixes worktree, same text):

- 25.11 vs 1.135 B/sample, 22.1x, 8 MiB segments, 641 series, 519-523
  samples/series/segment; 1 MiB row 26.00 / 2.428 / 10.7; blocks 1.05-1.12
  B/sample, head + snapshot 10.7 KB, streams 8-18 KB; Prometheus v3.17.0,
  node_exporter v1.13.1, 1 s scrape: ADR 0040 "Measurements".
- All-raw alternative smaller for 317 of 1,923 blocks, saves 0.7%; median
  mantissa one digit: ADR 0040, same section.
- Random full-precision float: ADR 0040 says about 9.25 B; a review
  measured 9.49 before and 8.73 after zstd on 4,096 random.random() values,
  so the post says "over 9 bytes before zstd".
- 4,096 round thousands: 6,375 B after zstd, 10,924 with 2% zeros: ADR 0040
  "The codec" (inputs not in the repo, not re-run).
- 100,000 syncs per roll (first layout); 13 to 15 syncs per roll at 8 MiB,
  64 KiB records, Linux container: ADR 0040 "The writer's fsyncs per
  roll", the paragraph "The measurement that holds (Linux, 2026-12-20)",
  on the unmerged gregoreo branch audit-fixes (a0fed3f). On origin/master
  (b0efcec) the same section has only the first run: 13 to 14, APFS,
  F_FULLFSYNC.
- MAX_BLOCK_SAMPLES 4096, COL_RECORD_TARGET 64 KiB: compacted.py,
  column_codec.py. Default segment 64 MiB: config.py DEFAULT_SEGMENT_SIZE.
  Builder expands and compares: compacted.build. Spawn pool of one,
  TIMEOUT_S = 600, RETRY_AFTER_S = 60: compactor.py.
- A start checks each older segment by name, form and size and trusts an
  unread .col; `gregoreo verify` checks the hash: ADR 0042. Bytes read
  8,480,366 / 84,579,758 (4 / 40 closed 1 MiB .seg files) before vs
  2,185,921 / 2,207,089 after: ADR 0042 "Measurements" (.seg-only bench).
- Hash chain and crash sweeps are not in parts 1-3; the chain is described
  in place, the sweeps are part 4.
- Codec corpus: 641 series; node-15s 4,200 samples/series, node-1s 4,496;
  about 3 MB each; 75 min / 17.5 h to record; two sleep gaps; repaired
  process_start_time_seconds; VictoriaMetrics v1.158.0: ADR 0041 and
  docs/bench/codec-corpus/2026-12-13/.
- Full-block rows: blocks 1.043 / .col 1.050 vs VM 0.459 (0.495 with
  indexdb) at 15 s; 0.940 / 0.947 vs 0.407 (0.425) at 1 s: ADR 0041.
  Ratios computed: 1.050/0.495 = 2.12, 0.947/0.425 = 2.23, 1.043/0.459 =
  2.27, 0.940/0.407 = 2.31. 65,638,400-byte segments for one block per
  series; 64 MiB default about 4,180 samples a series and about 1.5% more
  bytes (estimated, not run): ADR 0041.
- Read-back: 43,660 of 2,692,200 (1.62%) and 43,232 of 2,881,936 (1.50%);
  largest relative 9.98e-13; table examples, 2427.770937513 ->
  2427.7709375129 and node_schedstat_* 31,583: ADR 0041 "Read back from
  VictoriaMetrics".
- VictoriaMetrics FAQ, section "Why do the same metrics have differences in
  VictoriaMetrics' and Prometheus' dashboards?": "VM may reduce the
  precision for float values with more than 12 significant decimal
  digits." Opened 2026-12-20 at
  https://docs.victoriametrics.com/victoriametrics/faq/. The earlier
  draft's "1 to 2 bytes a sample published by Prometheus and
  VictoriaMetrics" had no source found and was dropped.
- Short-block rows 26 / 64 / 512, .col overhead 0.8 and 2.2 B/sample,
  2.7-5.0x at 15 s (projected): ADR 0041 "Measurements". 77% / 78% of
  timestamp dods non-zero; 15 s about 11% more than 1 s: ADR 0041.
- Timestamps against values, the rounding A/B and the shared timestamp
  column: re-derived 2026-12-20 in the gregoreo dev container (audit-fixes
  worktree, `docker compose --profile dev run --rm -T dev uv run --locked
  python -` with the script on stdin, no volume flags). For each corpus
  (bench/corpus/node-{15s,1s}.jsonl.zst via bench.corpus.read_corpus) and
  each of its 641 series, the first 4,088 samples (2,620,408 per corpus):
  sum of len(encode_block(t, v)); sums of len(zstd.compress(
  encode_timestamps(t))) and len(zstd.compress(encode_values(v)))
  separately; sum of len(encode_block(t, r)) with
  r = [float(f"{x:.12g}") for x in v]; the number of distinct timestamp
  columns. Per sample, 15 s / 1 s: blocks 1.040 / 0.937 (no 12-byte head;
  + 0.003 gives ADR 0041's 1.043 / 0.940); timestamps alone 0.535 / 0.503;
  values alone 0.481 / 0.416; rounded blocks 0.999 / 0.909 (1.002 / 0.912
  with the head), saving 3.9% / 3.0%; values changed by the rounding
  3.4% / 3.3%; distinct timestamp columns 1 and 1 (all 641 identical).
  Arithmetic, not a built format: 0.481 + 0.535 / 641 = 0.482. The same
  layout measured (each distinct timestamp column compressed once, values
  per block with their count): 0.483 at 15 s, "B shared column" in
  scripts/gregoreo-10/group_zstd.py, output recorded in part 10's source
  comment and re-run 2026-12-20 in the same container; the post uses
  0.483, the value part 10 uses too.
- The next .col change (one zstd frame over a group of series) decided
  2026-12-20, after these measurements; part 10 records the decision.
- Precision at the ingest gate: an idea noted on 2026-12-13, not an ADR,
  not built.

Charts (static/images/gregoreo-4/, each with a -dark variant) are generated
by scripts/gregoreo-4/gen.py from data.json (codec bytes) and bars.json (bar
numbers with their sources): 400 units wide, no text under 13 units (about
11 px in the 335 px column of a 375 px viewport); animations play once in
under 5 s and keep their last frame; reduced motion shows the last frame.
Every byte in timestamps, value-exponent, value-mantissas and block comes
from gregoreo/facts/infrastructure/column_codec.py on
bench/corpus/node-15s.jsonl.zst:
- node_cpu_seconds_total{cpu="0",mode="idle"}, samples 10-15: timestamps
  13 B "e0 c7 e7 ed ee 66 b0 ea 01 00 00 00 08", values 12 B
  "03 00 be eb ea 2b f0 16 26 02 07 08", streams 26 B, block 35 B.
- node_load1 samples 0-5 -> exponent -2, mantissas 21 17 13 10 15 12.
- First 4,096 samples of the cpu idle series: streams 8,728 B, block
  4,322 B = 1.055 B/sample; timestamps alone 2,193 B and values alone
  2,088 B after zstd; 3,138 of 4,094 timestamp dods non-zero.
- node_network_receive_bytes_total{device="lo"}, 0.0 everywhere: block
  2,204 B (0.538 B/sample), values alone 19 B after zstd.
compaction.svg is a schematic of the order in compactor.py / compacted.py.
-->

# Gregoreo, part 5: From 25 Bytes a Sample to One, and Why Timestamps Are Half of It

[Part 1](/posts/write-ahead-log-from-scratch/) built the write-ahead log,
[part 2](/posts/gregoreo-checks-in-the-write-path/) put checks in its write
path, and [part 3](/posts/gregoreo-remote-write/) took samples in over
Prometheus remote write. None of them compressed anything: every sample in
the log took a fixed-size entry.

This part is about what a closed segment of that log becomes. A closed
segment went from 25.11 bytes a sample to 1.135 without losing a bit, and
to 1.05 at the usual 15 s scrape interval. Then I compared it with
VictoriaMetrics on the same samples, and VictoriaMetrics stored less than
half of gregoreo's bytes. I expected the difference to be value precision,
because VictoriaMetrics rounds. Measured, rounding explains about 4% of
gregoreo's bytes. The rest of the gap is timestamps.

## Twenty-five bytes is right for writing and wrong for keeping

The log is a directory of segment files, `wal/<start>.seg`, 64 MiB each by
default. A new one starts when the active one is full, and retention
deletes the oldest. Inside a segment, a sample is an entry in a WAL record:
series id, timestamp, value, about 25 bytes, with every series interleaved
in the order the samples arrived.

That layout suits writing (one record per batch, part 2's group commit).
Why it suits reading badly is
[part 10](/posts/gregoreo-seg-and-col/)'s subject. This part is about the
bytes: cold storage, the next project, will keep closed segments in object
storage for years, so their format is paid for, per byte, that long.

Columnar time-series stores get far below 25 bytes by keeping each series'
samples together and encoding timestamps and values for what they are.
That became the goal, with gregoreo's own rules kept: the WAL stays the
only source of truth, compaction is lossless down to every bit and every
LSN, alert latency doesn't move, and a crash at any point leaves exactly
one valid form of each segment.

## The hot tail stays a log

Not every closed segment is compacted. The active segment and the newest
closed one are the *hot tail* and stay plain `.seg` files. Every older
segment becomes a `.col`, one at a time, oldest first.

The reason is the checks. A check that starts, or one that comes back after
a restart without its saved state, warms up by replaying samples from the
start of the newest closed segment. So alerting only ever reads `.seg`
files and never decodes a `.col`. The rule goes by position: a check warms
up from the same samples whether the older segments have been compacted yet
or not, so a compacted store decides exactly like an uncompacted one.

Oldest first, because retention deletes oldest first, so "every closed
segment but the newest is a `.col`" stays a rule with no holes in it. A
segment that never builds holds back every newer one. That is a bug or
damage, and every warning names the segment and the backlog behind it.

## Timestamps: deltas of deltas

Inside a `.col`, each series' samples are a *block* of two columns, at most
4,096 samples long. The encoding follows VictoriaMetrics' style, because
each step is a few lines with a plain rule: easy to get right in Python,
and easy to port one to one to Rust later.

Timestamps are stored as deltas of deltas. The first number is the
timestamp itself, the second the first delta, and from then on only the
change in the delta. Each number is zigzag-encoded, so small negative
numbers stay small, and written as a varint, 7 bits a byte. A regular
scrape has a constant delta, so almost every number after the second is 0,
one byte.

Here are six real timestamps from the committed corpus (more on it below),
fed through gregoreo's encoder:

![Delta of delta on six real timestamps 15 s apart: 13 bytes in all; every regular step is one 00 byte, and a sample 4 ms late is one byte, 08](/images/gregoreo-4/timestamps.svg)

The first timestamp costs 6 bytes and the first delta 3. After that,
regular steps are `00`, and the sample that came 4 ms late is `08`, still
one byte. Real scrapes are rarely that regular, though: in the first 4,096
samples of this series, 3,138 of the 4,094 deltas of deltas aren't zero.
Each is still about a byte, so before zstd the timestamps cost about a byte
a sample. That number comes back at the end.

## Values: one exponent per block

Values get the same treatment, after a step that makes them integers. Each
float becomes the shortest decimal that reads back as the same double
(Python's `repr`, Rust's `ryu`): 0.1 is mantissa 1 at exponent -1, where
its exact binary value has 55 digits. A block then takes one exponent, the
smallest its values need, so every value is an integer at it:

![One exponent per block: node_load1's 0.21, 0.17, 0.13, 0.1, 0.15 and 0.12 become mantissas 21, 17, 13, 10, 15 and 12 at exponent -2](/images/gregoreo-4/value-exponent.svg)

Without a shared exponent, deltas would mean nothing: 0.1 alone is (1, -1)
and 0.15 is (15, -2). At exponent -2 they are 10 and 15. The mantissas then
go through the same delta of delta as the timestamps. For a counter growing
at a steady rate, that leaves small corrections:

![A counter's mantissas as delta of delta: from 459639.99 to 459713.94 the counter grows about 1,480 a step, so from the third value each takes one byte; 12 bytes for 6 values](/images/gregoreo-4/value-mantissas.svg)

What has no decimal form is stored raw, 8 bytes, and flagged in a bitmap:
NaN with any payload (Prometheus' staleness marker is one), the two
infinities, -0.0, and a value whose mantissa doesn't fit an int64 at the
block's exponent. A bitmap of zeros, the usual case, shrinks to nothing
under zstd.

## A block, and where its bytes go

A block is the sample count, the timestamps and the values, compressed as
one zstd frame (from Python 3.14's standard library), so a reader decodes
one series without its neighbours:

![A block of 6 real samples is 26 bytes of streams; the full 4,096-sample block of the same series is 8,728 bytes of streams and 4,322 after zstd, 1.055 bytes a sample against 25 in the WAL](/images/gregoreo-4/block.svg)

Six samples take 26 bytes of streams, against 150 in the WAL. zstd makes
that tiny block larger, 35 bytes, because a frame has a fixed cost. The
whole 4,096-sample block of the same series takes 4,322 bytes, 1.055 a
sample.

About half of that block is timestamps: compressed on their own, they take
2,193 bytes and the values 2,088. (The two add up to a little less than the
block: these streams compress slightly better in two frames than in one.)
A series that is 0.0 at every sample, the loopback interface's received
bytes, shows it from the other side: its values compress to 19 bytes, and
its block still takes 2,204, 0.538 bytes a sample, almost all of it
timestamps.

I rejected two alternatives to this codec. Gorilla's XOR of float bits is
packed bit by bit, which is slow and error-prone in Python; I haven't
measured its bytes on this corpus. OpenZL is a young C library with no
standard-library binding: a native dependency, and an external contract for
data kept for years.

## 25.11 bytes became 1.135

The first measurement used a real Prometheus scraping a real node_exporter
every second (641 series, counters and gauges as a Linux machine has them),
remote-writing to gregoreo, which compacted in the background as it would
in production. For every `.col`, the test compared it with the `.seg` it
replaced, both as whole files.

![A closed segment as a .col takes 1.135 bytes a sample against 25.11 in the WAL, 22 times less, with 8 MiB segments of real node_exporter data; with 1 MiB segments 2.428 against 26.00](/images/gregoreo-4/seg-vs-col.svg)

With 8 MiB segments, a series has 519 to 523 samples per segment, and the
`.col` is 22.1 times smaller than the `.seg`. The blocks take 1.05 to 1.12
bytes a sample. The rest is the segment's head and the snapshot of state
each segment begins with (10.7 KB together), and the index and other
streams (8 to 18 KB). With 1 MiB segments the ratio is 10.7, because a
block of 64 samples pays for its frame and its first, undeltaed timestamp
and value over very few samples. That effect comes back below.

The codec has a known weak spot: a full-precision random float, with no
short decimal, costs over 9 bytes before zstd, more than its 8 raw bytes. A
per-block "all raw" mode would fix it, so I measured whether real data
needs one. An all-raw encoding would have been smaller for 317 of 1,923
blocks of the 8 MiB run and would have saved 0.7% of the block bytes. The
median mantissa in this data has one digit. Not worth a format change.

Zeros have a cost of their own: a zero is (0, 0), so one `0.0` among round
thousands pulls the block's exponent down. 4,096 round thousands take
6,375 bytes after zstd, and 10,924 with 2% zeros among them. Fixing that
changes the format, so it waits for version 2.

## Lossless, proven before anything is written

"Lossless" is a claim, so the builder proves it every time. After encoding a
segment, it rebuilds every logical record of the segment from the `.col` and
compares them with the `.seg`'s records, byte for byte and LSN for LSN. A
`.col` that fails is never written. The rebuild puts back each record's
exact bytes, including how the original batches were grouped into records.
So the CRCs come out identical, and so does the hash chain: each segment's
header carries a hash of the previous segment's records, and the next
segment still chains to this one.

The encoding is also canonical: every input has exactly one encoding, and
the decoder accepts only that one, which the fuzz tests check. zstd's own
output isn't canonical (it varies with level and library version), so the
canonical bytes are the uncompressed streams, and each `.col` also carries
a physical hash of the file as written.

## A `.col` is a record file, and syncs scale with bytes

The layer that writes the log's files knows only record files: open,
append, read from an offset, delete. So a `.col` is a sequence of ordinary
WAL records, each with its CRC and the same 64 KiB payload cap, with blocks
packed into those records and an end record of fixed size last. What else
it holds and how a reader finds a block is in
[part 10](/posts/gregoreo-seg-and-col/).

A `.col` is complete once its end record is durable. Without it, it's
unfinished work, and recovery deletes it. That needs no atomic rename,
which object storage doesn't have either.

There was a cost hiding in that choice. Every append is synced (part 1's
rule), and my first layout had one record per block: 100,000 series meant
100,000 syncs per segment roll. Blocks are now packed, greedily and in
order, into records of up to 64 KiB, so syncs scale with the size of the
`.col`: 13 to 15 syncs per roll at 8 MiB segments of node_exporter data,
measured in a Linux container on a branch that isn't merged yet (the first
run, on macOS, counted 13 to 14). They are written in slices between batches,
so an incoming scrape waits behind at most one slice of compaction.

## Built in a child, committed by a fact

Encoding a segment is CPU work, and Python has a GIL. Building on the writer
thread would stall ingestion and checks, and delay alerts.
So `ingest` keeps a pool of one child process, started by spawn (a fork
would copy `ingest` mid-flight). The child reads the closed `.seg` by path
(it's immutable once closed), builds the `.col`, proves it lossless and
sends the records back. It never writes. A child that crashes, hangs past
ten minutes or fails leaves the `.seg` in place, with a warning and a retry
a minute later.

![Compaction: a child groups a segment's samples into one block per series and proves the result lossless; the writer appends the .col, then the SegmentCompacted fact, then deletes the .seg](/images/gregoreo-4/compaction.svg)

The writer thread does the rest, in that order: it appends the `.col`'s
records, then a fact (an event recorded in the log),
`SegmentCompacted(start, end, size, physical hash)`, synced like every
other record, and then deletes the `.seg`.

The order is the invariant. Before the fact, the `.seg` holds the segment
and recovery deletes any `.col` beside it. After the fact, the `.col` holds
it and must be there, of the size the fact records, or a start refuses;
`gregoreo verify`, a separate read-only command, checks the hash. Every
crash point leaves exactly one form that recovery accepts, and the
[crash sweeps of part 4](/posts/gregoreo-tested-like-sqlite/#each-crash-test-sees-a-different-kind-of-bug)
check every one of them. Once committed, the `.col` is the only copy of
that segment, the WAL in another form, which
[part 10](/posts/gregoreo-seg-and-col/) takes further: a `.col` is not a
cache.

A start doesn't decode any `.col` either: it checks the older segments
against the manifest, the list of segments in the active segment's
snapshot, without opening them, so what it reads stays flat as
history grows ([part 10](/posts/gregoreo-seg-and-col/) has the numbers).

## The same samples into both databases

1.135 bytes a sample says little about whether the codec is good. Bytes per
sample depend heavily on the data: round counters compress to almost
nothing, full-precision gauges don't, and a 1 s scrape is the easy case.

So I built a corpus: real samples, recorded once, committed to the
repository, and replayed into both databases through the same input path,
Prometheus remote write. Both sides get exactly the same samples on every
run, and a codec change shows up as a changed number in minutes instead of
another day of recording.

There are two corpora, both from node_exporter with 641 series. One was
scraped every 15 s (4,200 samples a series) and one every second (4,496),
each long enough for every series to fill a 4,096-sample block. They are
about 3 MB each, compressed. Recording took 75 minutes at 1 s and 17.5 hours
at 15 s, once.

Two choices keep the comparison honest. Values are stored as float64 bit
patterns, so neither a NaN's payload nor the sign of -0.0 can be lost on
the way, and the recorder decodes remote write with its own decoder, so
what is measured isn't decoded by the code that encodes it. And both sides
divide by the samples *sent*: a database that dropped or merged rows would
otherwise look cheaper. The 15 s corpus has two gaps in every series, where
the recording laptop slept; both databases get the same gaps. One series
was repaired before committing, after anonymizing its wall-clock values
with a binary float add had put in digits no exporter wrote (ADR 0041 has
the story).

## On the same samples, 2.1 to 2.3 times VictoriaMetrics' bytes

Each corpus was replayed into gregoreo and into VictoriaMetrics v1.158.0
(single node, with a forced flush and merge before its size was read). The
gregoreo segments were sized for one full block per series, 4,088 samples a
series. With the 64 MiB default, a series gets about 4,180 samples a
segment, a full block and a small second one, which ADR 0041 estimates at
about 1.5% more bytes.

![On the same samples a full-block .col takes 1.050 bytes a sample at 15 s and 0.947 at 1 s; rounding values to 12 digits brings the blocks from 1.043 to 1.002 and from 0.940 to 0.912; gregoreo's timestamps alone take 0.535 and 0.503, more than VictoriaMetrics' whole storage at 0.459 and 0.407, or 0.495 and 0.425 with its index](/images/gregoreo-4/vs-victoriametrics.svg)

Like for like, the whole `.col` against VictoriaMetrics with its series
index, gregoreo takes 2.1 times the bytes at 15 s (1.050 against 0.495) and
2.2 times at 1 s (0.947 against 0.425). Blocks against storage without the
index, it's 2.3 times. The blocks alone are 1.043 and 0.940, so the
`.col`'s structure adds little. gregoreo's hot tail, two segments at 25 bytes a
sample, comes on top of these figures.

The 15 s corpus costs about 11% more than the 1 s one. Both have
millisecond jitter, with 77% and 78% of timestamp deltas of deltas
non-zero, so more likely a counter moves further, and less regularly,
between two scrapes 15 s apart. That isn't measured per series.

## VictoriaMetrics rounds, and that explains little

gregoreo's builder already proves its `.col` gives back every bit. For
VictoriaMetrics I added a read-back: after its size is read, every sample
is exported again, matched to its corpus series by labels and timestamp,
and compared as float64 bits, with no tolerance.

Every timestamp came back exactly. Of the values, 43,660 of 2,692,200
(1.62%) came back changed at 15 s, and 43,232 of 2,881,936 (1.50%) at 1 s,
by at most about one part in 10^12:

| corpus value | VictoriaMetrics value | what happened |
|---|---|---|
| 381.56100000000004 | 381.561 | one ulp from a short decimal, given back as that decimal |
| 2428.018570912 | 2428.01857091 | 13 significant digits, changed from the 12th or 13th on |
| 1.0000021538085937 | 1.000002153808 | 17 digits, changed the same way |
| 7013.654424667 | 7013.65442466 | the largest relative difference, 9.98e-13 |

This is documented behaviour. VictoriaMetrics'
[FAQ](https://docs.victoriametrics.com/victoriametrics/faq/) says it "may
reduce the precision for float values with more than 12 significant decimal
digits". The read-back measures how often that bites on node_exporter data:
1.5 to 1.6% of values, mostly `node_schedstat_*_seconds_total`
(nanoseconds expressed as seconds), with 31,583 of the differences at 15 s.
It isn't always fewer digits: 2427.770937513 came back as 2427.7709375129.

I expected that rounding to be the gap, and it's easy to test on gregoreo's
side: round every corpus value to 12 significant digits and encode the same
blocks again. My rounding is blunter than VictoriaMetrics' (it changes 3.4%
of values, theirs 1.6%), so it overstates what rounding can buy. It saves
3.9% of the block bytes at 15 s and 3.0% at 1 s. The gap is more than half
of gregoreo's bytes.

## The gap is timestamps

Split by stream, each compressed on its own, gregoreo's full blocks are
0.535 bytes a sample of timestamps and 0.481 of values at 15 s, and 0.503
and 0.416 at 1 s. The timestamps alone cost more than everything
VictoriaMetrics stores, 0.459 and 0.407. With values at zero bytes,
gregoreo would still be larger.

Two things make them expensive. The first is jitter: three quarters of the
deltas of deltas aren't zero, so the one `00` byte a step of a regular
scrape is the exception. The second shows in the corpus itself: all 641
series of each corpus have the identical timestamp column, because one
scrape stamps every series it returns with one time. A `.col` stores that
column 641 times, once in every block.

That pointed at the next step, which was still undecided when these
numbers were taken ([part 10](/posts/gregoreo-seg-and-col/#the-next-col-decided-and-not-built)
has the decision made since). Stored once per segment, that column would
cost 0.535 / 641 bytes a sample; measured, values alone plus one column
take 0.483 at 15 s, next to VictoriaMetrics' 0.459. That is the best
case, on a corpus from a single target where every series shares one scrape. A real tenant has many
targets, each with its own column, and a format that shares columns has to
find them. What that would cost and save on real data, and what jitter
costs a series on its own, is what the corpus can answer in minutes.

It also weakens an idea I had before this measurement: deciding value
precision at the ingest gate, rounding every sample to about 12 digits
before it reaches the WAL, to close the gap the way VictoriaMetrics does.
The gate may still be worth having for other reasons, but on these numbers
it buys about 4% of the bytes and leaves the gap where it was.

## Many series cost more than a weaker codec

The corpus replay also ran at smaller segments. A block holds one series' samples
within one segment. A tenant with 100,000 series in a 64 MiB segment gets
about 26 samples a series, and every block pays its first, undeltaed
timestamp and value, its 12-byte head (series id and length) and a zstd
frame over those 26.

![Short blocks cost more: at 26 samples a series per segment a .col takes 5.254 bytes a sample, at 4,088 it takes 1.050 (15 s corpus)](/images/gregoreo-4/block-length.svg)

At 512 samples the blocks cost 17% more than full ones, at 64 about twice
as much, and at 26 about three times. The whole `.col` adds its per-segment
head, streams and index on top: 0.8 bytes a sample at 64, and 2.2 at 26.

The small segments are a proxy for many series; no real tenant with 40,000
to 100,000 of them was measured. On that proxy, such a tenant would pay 2.7
to 5.0 times the full-block bytes for its `.col` files at 15 s.
VictoriaMetrics merges its parts over time, so its blocks aren't bounded by
a segment; it wasn't run at short blocks.

So there are two levers. At full blocks, the gap to VictoriaMetrics is
mostly timestamps. At short blocks, block length costs up to 5 times more,
and merging `.col` files across segments into longer blocks would address
it.

## Open questions

- What does a timestamp column shared between series cost and save on a
  corpus with many targets, and how much of the per-series cost is jitter
  that a different timestamp encoding could absorb? (Since then the next
  format change has been decided another way:
  [part 10](/posts/gregoreo-seg-and-col/) has the decision.)
- A zero that pulls a block's exponent down and a block format that merges
  across segments both need format version 2. Both come after the group
  frame [part 10](/posts/gregoreo-seg-and-col/#the-next-col-decided-and-not-built)
  decides; which of the two follows it is open.
- Cold storage: closed `.col` files moved to object storage through an
  optional adapter, S3 first, with only the hot tail kept locally.
- The figures are for one exporter's mix of counters and gauges. Another
  workload, especially one with many full-precision gauges, may compress
  differently, and rounding may matter more there.

The design decisions behind this post, with their options and costs, are
in
[ADR 0040, compacted segments](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0040-compacted-segments.md),
[ADR 0041, the codec corpus](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0041-codec-corpus.md)
and [ADR 0042, local recovery](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0042-local-recovery.md).
The raw corpus reports are in
[docs/bench/codec-corpus](https://github.com/tczerminski/gregoreo/tree/master/docs/bench/codec-corpus/2026-12-13).

Code is on [GitHub](https://github.com/tczerminski/gregoreo).
