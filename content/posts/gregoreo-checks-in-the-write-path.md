+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 2: Checks in the Write Path, and a Benchmark That Argued Back"
date = "2026-12-10"
description = "Part 2 of gregoreo: alert checks in the write path, at-least-once delivery as a domain event, and benchmarks against polling and VictoriaMetrics + vmalert."
tags = [
    "databases",
    "monitoring",
    "alerting",
    "benchmarking",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 2 puts alerting checks into the write path, so each sample is judged
the moment it is durable, and measures that against a rule engine that
polls. Polling every 60 s never fired for 91% of the anomalies shorter than
a minute; checks in the write path missed none of 120.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!-- The update note below links parts 3, 6 and 9, which are drafts: it must go live together with them. -->

> Update, 2026-12-20: several designs in this post have changed since it
> was published. A quarantine is now written down, as a `CheckQuarantined`
> fact in the WAL that every later start obeys, so a fixed check no longer
> comes back on its own after a restart
> ([part 6](/posts/gregoreo-log-at-the-heart/#derived-files-and-problems-as-facts)).
> Every decision a sample causes is recorded in that sample's WAL record,
> so every alert is explained from facts that are never changed
> ([part 6](/posts/gregoreo-log-at-the-heart/#decisions-are-written-with-their-samples));
> the check's state machine is now one table in the domain, 13 rows keyed
> by (before, after, cause) ([part 9](/posts/gregoreo-state-machines/)).
> The store no longer delivers: its notifier refuses every notification,
> a separate `deliver` process follows the audit and writes a journal,
> and until `deliver` can report back, the log records no `Delivered`
> ([part 9](/posts/gregoreo-state-machines/#deliver-two-machines-and-one-step)).
> "One file" became one source of truth with derived files allowed
> ([part 6](/posts/gregoreo-log-at-the-heart/#derived-files-and-problems-as-facts)).
> And the CPU comparison below should be read as what it is: the CPU of
> the Python reference, which is written to be read and tested, not to be
> fast. Since 14 December the project publishes no CPU or timing figures
> of the Python version against other engines (ADR 0046); a later run
> came out the other way round, which is the point. Performance is the
> job of the Rust implementation, checked against the Python one. The
> post below describes gregoreo as it was on 10 December.

<!--
Numbers: push vs poll from run 20261209T114746Z (commit 6f73c14), except
"before routing" (105058Z), "routing" (112135Z) and group commit (122708Z);
stack from stack-20261209T141008Z (commit 34534bf).
-->

# Gregoreo, part 2: Checks in the Write Path, and a Benchmark That Argued Back

[Part 1](/posts/write-ahead-log-from-scratch/) built the write-ahead log that
everything in gregoreo is derived from, and ended with a promise: the first
real checks on top of it, and the first measurements of whether evaluating
them in the write path actually beats polling.

Both happened. The checks were the easier half. The measurements took
longer, because the benchmark kept finding things, mostly in my own code
and more than once in the benchmark itself. Along the way it also became
clear what gregoreo is for: one box for the whole alerting stack, with the
database as one part of it.

## A check is a projection that makes decisions

In part 1 a projection was anything that consumes the log: `apply(entry)`,
deterministic, no side effects. A check is a projection with one extra
method:

```python
class Check(Projection, Protocol):
    name: str

    def drain(self) -> list[Transition]: ...
```

`apply` stays pure. When a series changes state, the check appends a
`Transition` to an outbox; whoever calls `drain` decides what to do with
it. That split is what makes replay safe: after a restart, the log is fed
through every check again and every decision is rebuilt, but nobody gets
notified twice just because the process restarted. Rebuilding a decision
and acting on it are different things, and only the store does the second.

Each transition carries the LSN of the sample that caused it. That is the
"why" from part 1: a decision points at exactly the data it was made on.

## Time comes from the samples

The first real design question was debounce: "fire only if CPU stays above
90% for 30 seconds", and the mirror image, "resolve only after it's been
fine for 30 seconds". Thirty seconds of *what*, though?

Not the wall clock. A check has to make the same decision on replay as it
did live, and replay happens minutes or days later. So time in a check is
data time: the timestamps of the samples it sees. "Held for 30 seconds"
means "the first sample above the threshold and the latest one are 30
seconds apart".

That choice has consequences I had to write down rather than wish away:

- If a series goes quiet for ten minutes and comes back still above the
  threshold, did it "hold" for ten minutes? A `max_gap` rule says no: a
  gap restarts the running clock. It never changes the state on its own,
  because a check can't decide anything about samples it never saw.
- NaN is no data. A NaN says nothing about any threshold, so a check
  treats it exactly like a missing sample: state, clocks and last-seen
  time stay where they were.
- Absence is someone else's job. "This series stopped reporting" can't
  be decided from data time at all: there is no sample to carry the time.
  That one is a wall-clock system alert, deliberately outside the checks.

## The check became a state machine

The first `ThresholdCheck` was a handful of fields and `if`s, and every new
rule (resolve delay, gaps) made it harder to say which combinations were
possible. So it became an explicit automaton with four phases:

```text
          above                held for_duration
   OK ──────────────▶ PENDING ──────────────────▶ FIRING
   ▲                     │                         │
   │ below               │ below                   │ below
   │                     ▼                         ▼
   └──────────────────── OK            RESOLVING ◀─┘
   ▲                                       │  │
   │       fine for resolve_for            │  │ above
   └───────────────────────────────────────┘  └──────▶ FIRING
```

`RESOLVING` is internal: to the outside world it's still `FIRING`, which
is exactly what "don't resolve yet" means. Every edge of the automaton is
one row in a test table (fourteen of them), which turned out to be the most
readable specification of the check I have.

## Delivering decisions: at least once

A transition in an outbox helps nobody; it has to reach a notifier. The
interesting part is crashes. The sample is durable the moment the WAL
append returns, so a decision made from it must not be lost just because
the process died before the notifier was called.

On restart the log rebuilds every decision anyway, so all the store needs
to remember is how far delivery got. Delivery is therefore at least once:
a transition is identified by `(check, series, lsn)`, so consumers can
deduplicate. One detail was wrong in my first plan and would have lost
alerts: the position can't simply move to "the last thing delivered". One
sample can produce transitions from several checks, and if the notifier
fails halfway through them, the position may only pass that LSN when
*every* transition at it went out.

My first place for that position was a small *cursor file* next to the
log: a second durability mechanism, with its own failure modes, for one
number. So it became a record: after each delivery round the store appends
`DELIVERED(up_to)` to the WAL, and on restart the latest position says
where delivery resumes. It's synced like any record. Losing one would only mean
delivering again, but recovery from part 1 relies on only the last record
ever being unsynced.

That record was bookkeeping at first: a cursor the checks never saw. Then I
admitted what gregoreo is meant to become: the whole alerting box,
routing, on-call schedules and escalations included. In that box, who was told, how, where and when *is*
the domain. It's also a fact the log can't rebuild: who is on call changes,
so a replay tomorrow can't say who was paged today. So a delivery round is
now a domain event. It holds every notification (which transition, to
whom, over which channel, where, when) and the position. Projections see
it like a sample, so an escalation ("Alice got it on Slack at 3:02 and
hasn't answered") will be just another projection.

## When a check crashes

Part 1 left this open: a projection that raises in `apply` runs after the
record is durable, so the write is safe but the check is now behind. Now
it gets *quarantined*: taken out of dispatch, listed by the store, with
the LSN it failed at. Replay hits the same record and quarantines it at the
same place again, so a bad check can never stop the store from starting.

My first version threw away the quarantined check's whole outbox. That
lost decisions it had made, correctly, from earlier records that simply
hadn't been delivered yet. Now those are salvaged: everything with an LSN
before the failing one is still delivered; whatever the failing record
produced goes away with the half-updated state.

Quarantine isn't written down: replay trips over the same record again.
So deploy a fixed check, restart, and it comes back on its own. The flip
side: a failure that doesn't repeat on replay (out of memory, say) lets the
check run again after a restart.

## One file

With the cursor file gone, the store is exactly one file: one thing to
run, copy, back up and reason about after a crash. That's now a rule:
anything that must survive a restart is a record in the WAL.

The inspiration is SQLite. A whole database in one ordinary file, which you
can copy, mail or check into a repository, is a large part of why it's
everywhere. Its own documentation says it
[competes with `fopen()`](https://www.sqlite.org/whentouse.html), not with
database servers. That's the operational simplicity I want for gregoreo,
even if it's a server.

Checking that rule found a bug. A new file's *name* lives in its
directory, and nothing synced the directory, so a crash right after the
first appends could lose the whole log. The directory is now synced once,
when the log is created. (And on macOS, `fsync` doesn't flush the drive's
cache; that takes `F_FULLFSYNC`, which is what the numbers below use.)

## Measuring push against poll

The thesis of gregoreo is that evaluating checks as data arrives (push)
beats a rule engine that queries the database every N seconds (poll). That
is a claim, so it needed a benchmark I'd be willing to show on a slide.

The setup:

- The same check logic runs in both models. Push runs the checks inside the
  store's write path. Poll asks the store every T seconds for the latest
  sample of every matching series and feeds it to the *same*
  `ThresholdCheck`. A test checks that polling at the scrape interval makes
  exactly push's decisions; if it ever fails, every comparison is void.
- The clock is virtual. Data time is simulated; nothing sleeps. Latency is
  data-time delay plus the measured processing time.
- The workloads are seeded: anomalies of known lengths, a spike of new series,
  a storm, and memory vs WAL durability.

The headline numbers:

- Push fires about 4 µs after the anomalous sample is written (in
  memory, on a virtual clock; more on that below). Polling
  every 15 s fires after 4 s at the median, every 60 s after 20 s.

![Push fires 4.19 µs after the anomalous sample is written; polling every 60 s fires 20 s after it at the median](/images/gregoreo-2/latency.svg)

- Polling every 60 s never fires at all for 91% of anomalies shorter
  than a minute. Push missed none of 120.

![Polling every 60 s never fires for 91% of the anomalies shorter than 60 s: 82% fall between ticks, 9% merge into an alert still on from an earlier one. Push missed 0 of 120.](/images/gregoreo-2/missed.svg)

- A WAL that syncs every sample spends 94% of each append waiting for
  the disk.

![A WAL append is 94% waiting for the disk: 2.12 ms of 2.24 ms per sample is the sync (F_FULLFSYNC); in memory the whole append takes 3.03 µs](/images/gregoreo-2/wal.svg)

That would make a nice slide. The more useful part was what the benchmark
found on the way.

## What the benchmark found

### My virtual clock was too kind to me

A `validate` command reruns a small configuration in real time, with real
sleeps. Latencies agree within 20 ms, but the same code runs 7–10x
slower in real time: a process that sleeps between scrapes wakes up on a
slower, colder CPU. So push's microseconds are a lower bound; in real time
they're milliseconds. Poll's delays are seconds, so the comparison stands,
but the slide changes.

### "Missed" meant two different things

A poll misses a short anomaly when no tick lands inside it, but also when
two anomalies come close together: it never sees the series recover, so the
second one gets no alert of its own. Both count as missed, shown apart.

### The spike measured my series IDs, not my checks

Adding 9,000 new series in one scrape was expensive even with no checks at
all. A profiler pointed at one line: a new series ID is
`max(existing IDs) + 1`, O(N) per new series, O(N²) per spike. It's now
computed once per batch.

![A spike is expensive because of new series, not checks: creating 9,000 series takes 0.38 busy s without any checks, 0.57 s with push's K=10](/images/gregoreo-2/timeline-spike.svg)

### My polling baseline was unfair

The first `latest(matcher)` scanned every series in the store. A real TSDB
has an inverted index from label pairs to series, so poll was being
charged for work no real system does. The registry now keeps that index.

### Every sample visits every check

The scenarios so far used K identical checks that each match every series:
the worst case for both models. Real rule sets are selective, so I added a
*mixed* scenario: series with job, metric and instance labels, and rules
that mostly select one job's one metric, some a whole metric, a few
everything.

That's where push broke. The store handed every sample to every check, and
each check threw away what it doesn't track: about 0.16 µs per check per
sample. With 1,000 checks of which a series matches 13, push paid 209 µs
per sample and could no longer keep up with the data in real time.

![Before routing: with 1,000 varied checks a series matches 13 of them, so push pays 209 µs per sample for 1,000 checks](/images/gregoreo-2/mixed-before-routing.svg)

Poll, with an index, only touches the series a rule selects. The fix is the
same idea pointed the other way.

## Routing samples to the checks that want them

A projection can now say which series it observes: `observes(labels)`.
The store asks once, when a series is defined, and keeps the observers of
each series. It's the observer pattern, but declared, not registered: a
check that subscribed itself from `apply` would still have to look at
every new series to decide. A sample is then one dictionary lookup and a
loop over a handful of projections; the other checks never see it.

```python
# when a series is defined: ask every projection, once
route = [p for p in projections if p.observes(labels)]
routes[series_id] = tuple(route)

# every sample: read the route
for projection in routes[series_id]:
    projection.apply(entry)
```

For a check, `observes` is its matcher, so routing changes no decision, only
the cost. Routes aren't stored anywhere: they're rebuilt from the
definitions in the log.

### Routing moved the cost, it didn't remove it

Push went from 209 to 71 µs per sample. 13 checks at under a microsecond
each don't add up to that, so I profiled again: after every append, the
store asked *all* 1,000 checks for transitions to deliver. Now it asks only
those it dispatched to.

| mixed, 10,000 series, 1,000 checks | push, µs per sample | utilization |
|---|---|---|
| before routing | 209 | 2.12 |
| routing | 70.9 | 0.74 |
| routing + draining only what was touched | 23.6 | 0.27 |

Utilization above 1.0 means push could not keep up with the data; it went
from that to a quarter of a core.

![After routing: with 1,000 varied checks a series matches 13 of them, so push pays 23.6 µs per sample for 1,000 checks](/images/gregoreo-2/mixed-after-routing.svg)

Samples are routed; definitions are not. A new series is still shown to
every check. For a series that lives for days that's nothing; for a burst
of new series, a deploy or a fleet of restarting pods, it's the cost. The
next step is the same idea once more: an index from label pairs to the
checks that mention them.

## Group commit: one sync per scrape

With a sync per sample, durable gregoreo couldn't keep up with even 1,000
series. Samples already arrive in batches, a scrape or a remote-write
request, so the caller says where a batch ends: `append_batch(samples)` is
one WAL record and one sync, and `append()` is a batch of one.

- Every sample keeps its own LSN, the offset of its entry inside the
  record, so a transition is still identified by `(check, series, lsn)`.
- A bad sample is rejected alone, as in Prometheus; the rest is written.
- A batch over 64 KiB is split into several records. A scrape of
  10,000 series is four syncs, not 10,000.

![Syncing once per scrape cuts a WAL append from 2.37 ms to 66.1 µs per sample at N=100 and 5.99 µs at N=10,000; push then fires 54.5 ms after the sample, once its scrape is on disk](/images/gregoreo-2/group-commit.svg)

At 10,000 series a durable append now costs 6 µs per sample, against
4.8 µs with no disk at all. The price is latency: a check sees a sample
only once its whole batch is on disk, so push fires 54 ms after the anomaly
instead of microseconds. Still seconds ahead of any poll.

## My polling baseline was unfair, again

Every cost comparison above had a flaw: my poll ran *inside gregoreo's
process*, where a query is a function call. A real poller like vmalert is
a separate process that sends every rule's query over HTTP to a database,
which parses it, evaluates it and serializes the answer: exactly what
gregoreo is meant to remove. The in-process poll still models *when* a
poller looks, so latency and misses stand. Its cost says nothing.

Cost isn't even the main thing a second process brings. vmalert and the
database are a distributed system, with its whole category of failures:

- A query crosses the network. It can time out or fail, and an evaluation
  that failed is an evaluation that didn't happen.
- A rule can be evaluated before the data it needs has arrived.
  That's why VictoriaMetrics hides the newest 30 s of data from queries by
  default, and why vmalert evaluates 30 s in the past: a 30 s delay, paid by
  every alert, to work around a race.
- There are two states. vmalert's pending alerts live in vmalert's memory,
  not in the database. They have to be restored after a restart, and they can drift
  away from the data.

In gregoreo a check sees a sample in the same process, in the same write,
in the order of the log. None of those failures can happen, because there
is nothing for them to happen between. Only delivering an alert to the
outside still crosses a network, and that's at least once, from the log.

And gregoreo replaces both vmalert and the database.
So I measured stack against stack:

- VictoriaMetrics and vmalert v1.158.0 as native binaries, on the same
  machine as gregoreo.
- gregoreo got an ingestion endpoint for Prometheus' text format, at the
  path where VictoriaMetrics accepts the same. Every scrape goes, byte for
  byte, to both.
- 7 minutes of real time per run, a scrape every 10 s, the mixed rule set
  translated to PromQL.
- CPU and memory of every process, from the OS.

![CPU of the whole stack: at N=100,000 and K=100 gregoreo uses 133 millicores, VictoriaMetrics + vmalert every 15 s 116](/images/gregoreo-2/stack-cpu.svg)

gregoreo's storage is a prototype: Python parsing text, every sample in
RAM, no compression. Storing 100,000 series with no checks at all costs it
102 millicores against VictoriaMetrics' 20, so the totals mostly measure
that. The question at this stage is a different one: what do the checks
cost on top of storage, and how fast do they alert?

| N=100,000, K=100 | gregoreo | VM + vmalert 15 s | VM + vmalert 60 s |
|---|---|---|---|
| CPU added by alerting (millicores) | 31 | 96 | 20 |
| median latency | 1.5 s | 40 s | 71 s |
| anomalies found | 4,777 of 4,777 | 4,777 | 3,255 |

![Memory of the whole stack: at N=100,000 and K=100 gregoreo holds 604 MiB, VictoriaMetrics + vmalert every 15 s 349 MiB](/images/gregoreo-2/stack-memory.svg)

Checking every sample as it arrives costs a third of what vmalert and the
database's answers cost every 15 s. Only vmalert every 60 s is cheaper,
and it never alerted for a third of the anomalies. At 10,000 series the
same holds: 100 rules asking the database, every 15 s, for data it has
just been given cost more than the checks.

![Detection latency: gregoreo alerts 153 ms after the anomalous sample is due; VictoriaMetrics + vmalert every 60 s alert 63.3 s after it](/images/gregoreo-2/stack-latency.svg)

Latency: gregoreo alerts 0.15–1.5 s after the sample is due,
VictoriaMetrics + vmalert 40–106 s, or 16 s with its 30 s query offset
turned down to 1 s.

None of this is an authoritative benchmark: single runs of 7 minutes, on
one laptop, with a prototype's storage. It wasn't meant to be one. It was
meant to confirm or refute an intuition: that checking samples as they are
written is cheaper and faster than asking for them again. It didn't refute
it, so it's worth building the storage under it properly.

## Where this is going: one box

Today an alert travels through four or five systems: an exporter, a TSDB, a rule
engine (vmalert or Prometheus) and an Alertmanager, and then usually a
paging service that knows the on-call schedule and the escalations. Each one
has its own state, its own config and its own failure modes, and they talk
over a network.

gregoreo is meant to be all of it in one system: the time series, the
checks, routing, on-call schedules and escalations, in one log. What that
could give:

- No gaps between systems: no queries that fail, no races between
  ingestion and evaluation, no state that has to be restored after a
  restart. The previous section measured what one of those gaps costs: a
  30 s delay on every alert.
- One trace, end to end. The sample, the decision it caused, who was
  paged for it, and later who acknowledged it are all in one log, linked
  by LSN. "Why was I woken up at 3 a.m.?" gets an exact answer.
- One way to recover. A restart, a new check warming up from history and
  a moved shard are the same thing: replaying the log. That would cover
  escalations too, since they are projections like any check.
- Fewer things to run. One kind of process and one file per shard to
  deploy, back up and reason about, and no queries asking a database for
  data it has just been given.

The price is the usual one for a monolith. It's one place to fail and one
thing to scale. And Alertmanager and the paging services are mature
products with years of edge cases behind them.

Scaling is where the comparison is most one-sided today. VictoriaMetrics
and vmalert scale very well: a cluster version that splits ingestion,
storage and queries, and rule evaluation that can be spread over several
vmalerts. gregoreo doesn't scale at all yet. It's one process and one
file, and in Python, one core. The plan is sharding by series, run the
Kubernetes way: an operator, probably in Go, with checks, routing, on-call
schedules and escalation policies as custom resources. Kubernetes then
already does much of the rest: validation, GitOps, access control, rollout
and a volume per shard. Checks across shards would still be our problem.
None of it is in the code yet. Whether the benefits are worth all this is
what the next parts have to show.

If they are, gregoreo won't stay in Python. Python is here for fast
prototyping: finding out cheaply whether the idea holds, and changing the
design ten times along the way. A version meant to run in production would
be rewritten, probably in Rust, maybe in C. The design and its reasons
would carry over; the 102 millicores Python spends just storing 100,000
series would not.

## Writing down why

Somewhere in the middle of all this I noticed that the most useful thing
this project produces is the reasons: why the LSN is a
byte offset, why delivery is at least once, why quarantine and not a
crash, why the cursor file went away. Those lived in commit messages and
in this blog. Now they also live next to the code, as comments that say
which options there were and what was paid, and in
[architecture decision records](https://github.com/tczerminski/gregoreo/tree/master/docs/adr),
one per decision, including the superseded ones. The numbers aren't frozen
in this post either: both benchmarks run in CI on every change, and the
[README](https://github.com/tczerminski/gregoreo#benchmarks) shows the
latest charts.

## Open questions

- Storage. Every sample stays in RAM forever, nothing is compressed, and
  parsing is Python. That's what lost the 100,000-series run, and it's
  next. The plan for retention: the WAL is the truth for the retention
  window only. Older history goes out through plugins to wherever you
  already keep it, and the WAL never drops what a plugin hasn't taken.
- New series still meet every check. An index from label pairs to the
  checks that mention them would route definitions the way samples are
  routed.
- Toward the box. That means recording failed deliveries,
  acknowledgements, on-call schedules and escalations, each as events in
  the same log.
- Check versions. A quarantined check is identified only by its name, so
  quarantine can't be written down yet.
- Remote write or no dependencies. Prometheus' remote write needs
  protobuf and snappy; gregoreo has no dependencies so far.

Code is on [GitHub](https://github.com/tczerminski/gregoreo).

<!--
Sources, checked 2026-12-20 against the gregoreo repository:
- Check protocol listing and the 14-row EDGES test table: commit 6f73c14,
  gregoreo/domain/checks/base.py and tests/test_checks.py.
- max_gap, F_FULLFSYNC and the directory sync: commit 34534bf,
  gregoreo/domain/checks/threshold.py and gregoreo/infrastructure/wal.py.
- Push/poll numbers: bench/results/20261209T114746Z/SUMMARY.md; routing
  table rows 209 and 70.9 from 20261209T105058Z and 20261209T112135Z; group
  commit (66.1 us, 5.99 us, 54.5 ms, 4.80 us in memory) from
  20261209T122708Z/SUMMARY.md and results.csv.
- Stack numbers: bench/results/stack-20261209T141008Z/STACK.md.
- Update note: ADR 0038 (CheckQuarantined, one-way quarantine), ADR 0049
  (decisions in the sample's record), ADR 0018 (one
  source of truth, derived files), ADR 0065 ("deliver" follows the audit,
  no Delivered reported back, ingest's notifier is Refusing),
  gregoreo/facts/domain/checks/phases.py (13 rows keyed by before, after,
  cause), all on origin/master b0efcec; the CPU paragraph: ADR 0046
  (Python CPU and timings are not published against other engines) and
  ADR 0022 (Python reference, Rust for performance); a later stack run,
  docs/bench/stack/STACK.md on origin/master, reverses the alerting CPU
  result (internal only, not quoted).
-->
