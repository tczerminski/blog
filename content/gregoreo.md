+++
title = "Gregoreo: start here"
description = "The start page of the gregoreo series: what gregoreo is, a glossary of the series' terms, three reading paths and all ten parts in order."
+++

## What gregoreo is

gregoreo is a time-series database in Python that runs alerting checks in
the write path, so every alert can be replayed and explained, by people
and by agents, from one log: the WAL. A check judges each sample as soon
as the sample is durable, and its decision is written in the same record
as that sample. Samples come in over Prometheus remote write, closed parts
of the log are compacted, and reads are served by a separate process. The
Python version is the reference, written to be read and tested; a faster
Rust version is planned and will be checked against it. The name comes
from the Greek γρηγορέω, "to keep watch". The code is on
[GitHub](https://github.com/tczerminski/gregoreo).

## Glossary

The series uses these words without always defining them. The meanings
are the ones in gregoreo's own glossary.

WAL
: The write-ahead log: the log of every record, synced before anything is
  acknowledged. It is the single source of truth, and everything else
  (check state, snapshots, the audit, `.col` files) is derived from it or
  is it in another form.

LSN
: A record's log sequence number, which is its byte offset in the log.
  Each sample in a batch record has its own LSN, the offset of its entry,
  and every fact is identified by its LSN.

Segment
: A piece of the log, from a start LSN to the next segment's start,
  deleted whole. A new one starts when the active segment is full (a
  roll), and each begins with a snapshot of the state a restart needs.

.seg and .col
: The two forms of a segment. A `.seg` holds WAL records in arrival order,
  every series interleaved. A `.col` is a closed segment in columnar form:
  each series' samples together in blocks, an index, and every other
  record kept. It expands back to the segment's records byte for byte, at
  the same LSNs, and once committed it replaces the `.seg`.

Hot tail
: The active segment and the newest closed one, always kept as `.seg`.
  Checks warm up from it and a start reads only it. It is defined by
  position (which segments), not by time.

Fact
: A domain event written to the WAL: something that happened and stays
  true, such as a sample, a decision, `ConfigApplied` or
  `CheckQuarantined`. Everything in the WAL is a fact, and a fact names
  what caused it.

Check
: The one kind of alerting rule. It follows the series its matcher
  selects, keeps a state per series and judges each sample in the write
  path. It is an extended state machine: a phase per series, plus a
  window and the debounces that guard its moves.

Debounce
: How long a check's condition must hold before a series fires, or before
  it resolves: a number of samples in a row, or a duration measured in
  sample timestamps, never by the wall clock.

Decision
: What a check decided, recorded as a fact: a series phase change or an
  alert change. It is written in the same WAL record as the sample that
  caused it, and names that sample.

Edge
: One allowed move of a series between its phases (ok, pending, firing,
  resolving), named for what happened, such as `FIRED` or
  `PENDING_CANCELLED`. Each edge is a row of the check's transition
  table; a move with no row is refused.

Audit
: `audit.log`, a second file beside the segments. It holds every fact
  except raw data (samples and series definitions), each decision with
  the sample that caused it, and retention never deletes it, so the
  history outlives the WAL's retention.

Compaction
: Rewriting each closed segment except the newest as a `.col`, oldest
  first, one at a time. It is lossless and is committed by a
  `SegmentCompacted` fact before the `.seg` is deleted. It is not
  downsampling.

Retention
: Deleting old data at each roll: closed segments whose newest sample is
  past the tenant's TTL, oldest first, and over a disk limit the oldest
  ones regardless. Each deletion is a `RetentionForced` fact written
  before the file goes.

Quarantine
: What happens to a check that fails: it is taken out of service at that
  LSN by a `CheckQuarantined` fact, so a restart quarantines it at the
  same place. Other checks and ingestion carry on.

Ingest and query
: The two main processes. `ingest` is the only one that writes the WAL;
  it takes samples in, runs the checks and compacts. `query` reads the
  same files read-only and serves pages, charts and explanations.

Remote write
: Prometheus' protocol for pushing samples to a receiver, used by
  Prometheus and vmagent. It is how samples enter `ingest`.

ADR
: An architecture decision record: one file per design decision in
  gregoreo's `docs/adr`, with its context, the options, the decision, its
  consequences, a status and a date. A replaced ADR is marked superseded
  and kept. The posts cite them by number.

## Reading paths

Pick the path closest to your background. A part not published yet shows
as plain text until its date.

If you come from monitoring and alerting:

1. [Part 2](/posts/gregoreo-checks-in-the-write-path/): why judging each
   sample as it is written catches anomalies that a poll every 60 s never
   sees.
2. [Part 3](/posts/gregoreo-remote-write/): what Prometheus and vmagent do
   with a receiver's status codes and retries, and how an HA pair can
   halve a debounce.
3. [Part 6](/posts/gregoreo-log-at-the-heart/): how a decision is stored
   with the sample that caused it, so "why did this fire last Tuesday?"
   still has an answer after retention.
4. [Part 9](/posts/gregoreo-state-machines/): the check's debounce as a
   state machine, where every move is a named fact you can point at.

If you come from storage and databases:

1. [Part 1](/posts/write-ahead-log-from-scratch/): the record format, the
   LSN as a byte offset, and the recovery rule that tells a torn write
   from corruption.
2. [Part 4](/posts/gregoreo-tested-like-sqlite/): a power cut at every
   system call, and the kind of bug that `kill -9` and LazyFS each miss.
3. [Part 5](/posts/gregoreo-compression/): a lossless columnar format for
   closed segments, compared with VictoriaMetrics on the same samples.
4. [Part 6](/posts/gregoreo-log-at-the-heart/): event sourcing with one
   writer and many readers, and an audit log that outlives retention.
5. [Part 10](/posts/gregoreo-seg-and-col/): why the log has two layouts
   and the reads live in another process.

If you come from Python and AI-assisted development:

1. [Part 4](/posts/gregoreo-tested-like-sqlite/): tests and code written
   by two separate agents, and the surviving mutants that show why.
2. [Part 7](/posts/gregoreo-inner-types-and-closures/): the traps of
   Python closures met while folding 169 helpers, each with a runnable
   example.
3. [Part 8](/posts/gregoreo-guardrails/): strict mypy, architecture tests
   and warnings as errors added on day 13, and what the late start cost.
4. [Part 9](/posts/gregoreo-state-machines/): a Hypothesis equivalence
   state machine that tests a transition table edge by edge against a
   model written by hand.

## All parts

1. 7 December 2026: [a write-ahead log for a database that watches](/posts/write-ahead-log-from-scratch/)
2. 10 December 2026: [checks in the write path, and a benchmark that argued back](/posts/gregoreo-checks-in-the-write-path/)
3. 20 December 2026: [remote write, and what the real senders did](/posts/gregoreo-remote-write/)
4. 28 December 2026: [tested like SQLite, by agents that don't grade their own work](/posts/gregoreo-tested-like-sqlite/)
5. 4 January 2027: [from 25 bytes a sample to one, and why timestamps are half of it](/posts/gregoreo-compression/)
6. 11 January 2027: [the log at the heart, and facts that explain every alert](/posts/gregoreo-log-at-the-heart/)
7. 18 January 2027: [a closure reads its names when it runs](/posts/gregoreo-inner-types-and-closures/)
8. 25 January 2027: [a rule a machine checks costs least on the first day](/posts/gregoreo-guardrails/)
9. 1 February 2027: [every edge a fact, the state machines under the alerts](/posts/gregoreo-state-machines/)
10. 8 February 2027: [two layouts for one log, and why reads live in another process](/posts/gregoreo-seg-and-col/)
