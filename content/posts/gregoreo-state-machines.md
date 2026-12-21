+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 9: Every Edge a Fact, the State Machines Under the Alerts"
date = "2027-02-01T09:00:00+01:00"
description = "Part 9 of gregoreo: why every lifecycle in gregoreo is an explicit state machine with one transition table, how the check's debounce makes it an extended state machine with bounded variables, and what the table buys: every transition named, so it can be explained, refused when nobody drew it, and tested edge by edge."
tags = [
    "state-machines",
    "alerting",
    "testing",
    "domain-driven-design",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 9 shows why every lifecycle in gregoreo is an explicit state machine
with one transition table: every edge gets a name, so it can be written as
a fact, refused when nobody drew it, and tested against a model written by
hand. The check's table has 13 rows, and a test writes them out by hand and
checks that each of the other 35 combinations is refused.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Publishing condition: keep draft = true until parts 6 to 8 are published.
Everything quoted and linked below is on gregoreo's master (checked with
git show origin/master:<path> on 2026-12-20, master at b0efcec); the
audit-fixes branch the runs used differs from master only in check.py's
threshold handling and one AGENTS.md line, neither of which is quoted.

Sources (gregoreo repository, audit-fixes worktree, 2026-12-20):
- The rule "lifecycles are explicit finite state machines ... never booleans
  and timestamps", tested by an equivalence state machine: AGENTS.md
  (Domain-driven design) and ADR 0048 ("Lifecycles are explicit finite state
  machines", with the "FIRING and resolved at once" example). ADR 0048 still
  calls the enum ThresholdPhase; the code calls it SeriesPhase.
- Part 2's "fourteen" edges: its section "The check became a state machine".
  The table since: 13 rows keyed by (before, after, cause).
- SeriesPhase, PhaseEdge, TRANSITIONS (13 rows: 10 caused by a sample, 3 by a
  dropped series), edge_of, IllegalTransition: gregoreo/facts/domain/checks/
  phases.py. WINDOW_RESTARTED "is the one edge that keeps the phase: a sample
  after a silence longer than max_gap opens the running window again":
  PhaseEdge docstring. The restart at count 1 and the reason (nobody knows
  what the value did during the silence): check.py, Check docstring and
  _continued. "A count going up is no fact": Check.edge.
- 35 refused triples = 4 * 4 * 3 - 13; Cause has SAMPLE, CONFIG and
  SERIES_DROPPED, and "a config never moves a series, so no row names it":
  tests/test_phases.py test_every_other_pair_is_refused, kinds.py.
- "evaluate asks the table for every move ... cost one dict lookup a sample":
  check.py, Check.evaluate comment. _wait, _held, _continued: check.py.
- SeriesState variants: series_state.py docstring. Snapshot struct "<BBQIBQ"
  = 23 bytes; the decode refusals ("window does not fit phase"; PENDING
  without a window would crash under a Duration debounce, now - None):
  series_state.py.
- MAX_SAMPLES = 2**32 - 1, count saturates: debounce.py and check.py
  (_COUNT_MAX). Samples/Duration sum type, None = no wait: debounce.py.
- eFSM wording (finite state = phase; variables = window since/count and
  last_seen; guards = debounce, resolve_debounce, max_gap): gregoreo/facts/
  docs/checks.md "The check is an eFSM", docs/glossary.md "Check". The
  update part (count + 1, or a restart at the sample): check.py _continued.
- 4 cells of 8 bytes for the phase machine in a check's state bound:
  gregoreo/facts/docs/check-language.md 12.2 (status Draft).
- Data time only, no wall clock: ADR 0005 and part 2. Import allowlist with
  no clock, no I/O, no randomness: tests/test_check_purity.py.
- SeriesPhaseChanged / AlertChanged, "every edge being a fact means the phase
  between two facts is constant": decisions.py. Recorded.cause is the LSN of
  the deciding sample: events.py, ADR 0049. Cause signatures on transition
  rows: ADR 0067, a direction ("Nothing changes in the code today").
- The LSN table and the Pending window after the cut: output of
  scripts/gregoreo-9/replay.py in the dev container on 2026-12-20 (fixed that
  day to read events through tests.stores.memory_events, the helper's name
  on the branch; output unchanged).
- Every figure's state, window, LSN and move: scripts/gregoreo-9/trace.json,
  printed by trace.py in the dev container on 2026-12-20 (real Check in a
  real memory store, real Deliverer and Journal over ScriptedAuditSource, a
  test fake; the deliver moves recorded by wrapping `step`). The skips check
  and its quarantine: same shape as tests/test_phases.py
  test_a_check_making_a_move_the_table_lacks_is_quarantined_as_a_fact; 0
  SeriesPhaseChanged facts in that store (trace.json phase_facts).
- Deliverer.State/Event and its 6-row table, fail-stop, resume from the sink;
  state assigned when the poll is done ("Stepped first, kept until the poll
  is done"): gregoreo/deliver/application/deliverer.py. Journal.Tail/Event
  and its 4-row table, the torn-line seal, UNSYNCED before writing:
  journal.py. step and IllegalTransition: gregoreo/deliver/domain/
  lifecycle.py. "deliver reports no Delivered yet": AGENTS.md.
- Second look: Look, Outcome, the 10-row TRANSITIONS keyed by a guard bool,
  "two | None values per follower ... the copies drifted, one could hold both
  at once": gregoreo/facts/infrastructure/second_look.py.
- Alert.State split from a three-valued state: ADR 0066 and base.py; told in
  part 7.
- HALeaders, "Changes only through apply and observe", no Enum:
  facts/domain/ha.py.
- The delivery problem: gregoreo/ingest/application/store.py _delivery_fact
  ("A two-state machine") reads Problems.delivery_failing(), a bool
  (facts/domain/problems.py), and two ifs write DeliveryFailing or
  DeliveryRestored; no Enum, no table, no refusal. ADR 0048 lists "delivery
  (a two-state machine, ADR 0038)" among the lifecycles. `grep -rlw
  TRANSITIONS gregoreo` finds the four machines named in the post. Its
  rewrite as an explicit machine is scheduled for the unmerged audit-fixes
  branch (revision ruling for this series, 2026-12-20); no code for it yet
  on that branch (checked at 7c51445).
- Check.State is Literal["live", "quarantined", "dead"]: check.py. No re-arm
  ("the way back is removing the check, a restart, adding it, a restart"):
  docs/glossary.md "Decision mismatch". Escalation, on-call schedules,
  overrides as FSMs "planned (ADR 0059)": docs/event-storming.md. Silences:
  named only in ADR 0048's list, no design found. Quarantine "isn't written
  down" and heals on restart: part 2, "When a check crashes"; a fact since
  ADR 0038.
- Tests: tests/test_phase_machine.py (PhaseMachine, 4 lanes, hand model,
  60 examples, 40 steps); tests/test_lifecycle.py (tables by hand, refusal
  of every outside pair, mermaid diagrams parsed and compared, two machines);
  tests/test_second_look.py. 51 passed over test_phase_machine.py,
  test_phases.py, test_lifecycle.py, test_marble_docs.py (2026-12-20).
- Hypothesis statistics: derandomized run, in the dev container on
  2026-12-20:
  docker compose --profile dev run --rm -T -e CI=1 dev uv run --locked \
    pytest --no-cov --hypothesis-show-statistics tests/test_phase_machine.py
  60 passing, 0 invalid; CI=1 loads the "ci" profile, derandomize=True
  (tests/hypothesis_profiles.py). Quoted lines verbatim, the 13 table rows
  of 22 event lines (the "Retried draw" line, the "no fact" lines, the
  restarts and the drop out of OK cut). Lowest table rows: RESOLVING -> RESOLVING
  WINDOW_RESTARTED 10.00% (6 of 60), drop out of RESOLVING 3.33% (2 of 60).
- Marble: tests/test_marble_docs.py runs every ```marble block under docs/ and
  gregoreo/*/docs/: 8 in checks.md, 1 in ADR 0043.
- AI agents: commits touching phases.py, lifecycle.py, second_look.py,
  test_phase_machine.py and test_lifecycle.py carry "Co-Authored-By: Claude"
  trailers; roles as in part 4 (ADR 0047).
-->

# Gregoreo, part 9: Every Edge a Fact, the State Machines Under the Alerts

[Part 2](/posts/gregoreo-checks-in-the-write-path/#the-check-became-a-state-machine)
said that the threshold check "became a state machine" once its `if`s got
hard to reason about, and its test table had fourteen edges. The table has
thirteen rows today, because the cause of a move joined the key and a
dropped series got rows of its own. That machine turned out to be the
start of a rule. gregoreo has four lifecycles written as explicit
machines: the phase of each series a check watches, the `deliver` process,
the tail of its journal, and the follower that reads files `ingest` is
still writing. One older lifecycle still breaks the rule; the last section
says which.

The rule is short. States are an `Enum`. Every allowed transition is one
row in one table. A transition the table lacks is refused, never ignored.
And a lifecycle is never a set of booleans and timestamps.

The table is not what makes a decision replayable. That comes from purity
and data time: a check reads no clock and does no I/O, so the same log
gives the same decisions, and [part 6](/posts/gregoreo-log-at-the-heart/)
shows how each decision is kept as an immutable fact next to the sample
that caused it, so an alert can be explained from the log long after. A
check kept as three flags, just as pure, would replay as exactly. What the
table adds is that every transition has a name. A named edge can be
written as a fact and pointed at, it can be refused when nobody drew it,
and it can be tested edge by edge against a model someone wrote by hand.
This post is about that.

As in [part 4](/posts/gregoreo-tested-like-sqlite/), the code and the
tests below were written and reviewed by AI agents under rules I set. The
figures are drawn from a trace of gregoreo's real code: every phase,
counter and LSN in them is one the code computed.

## What flags allow

Take the check's series. Written the obvious way, a series is a few
fields: is it firing, when did it start waiting to fire, when did it start
waiting to resolve.

```python
firing: bool
pending_since: int | None
resolving_since: int | None
```

Three fields, eight combinations. Only four of them mean anything. The
others are still values the program can hold: `firing=False` with
`resolving_since=70` is a series waiting to resolve an alert it never
fired. Code that reads `firing` says it's fine; code that reads
`resolving_since` is counting down to a resolve. Both are right about
their own field, and nobody is right about the series.

![A sketch of a design gregoreo does not use: three fields, firing, pending_since and resolving_since, have 8 combinations; gregoreo's SeriesState has a variant for 4 of them (OK, Pending, Firing, Resolving). The other 4, such as resolving without ever firing, are values the fields can hold and the machine cannot.](/images/gregoreo-9/flags.svg)

The figure is a sketch of a design gregoreo doesn't use, but gregoreo
did pay for this twice. The file follower once kept "a doubt" and "a
problem" as two optional values; the code's own comment says the copies
drifted and one follower could hold both at once. And an alert could once
be stored as `pending`, although an alert is never pending;
[part 7](/posts/gregoreo-inner-types-and-closures/#a-classs-state-lives-in-the-class)
tells how `Alert.State` was split out to make that unrepresentable.

The second cost of flags is quieter. Nothing in them names an edge. "Why
did it fire?" means "which fact moved this series from waiting to firing?",
and with flags there is no such fact to point at, only a boolean that was
false before and true after.

## The check's machine

A series in a check is in one of four phases, `SeriesPhase`: `OK`,
`PENDING` (above the threshold, waiting to fire), `FIRING`, and
`RESOLVING` (at or below it, waiting to resolve; to everything outside
the check it is still firing). The moves between them are one table in
[`phases.py`](https://github.com/tczerminski/gregoreo/blob/master/gregoreo/facts/domain/checks/phases.py):

```python
# trimmed: the comments are cut
TRANSITIONS: Mapping[tuple[SeriesPhase, SeriesPhase, Cause], PhaseEdge] = {
    (_OK, _PENDING, Cause.SAMPLE): _E.PENDING_ENTERED,
    (_PENDING, _OK, Cause.SAMPLE): _E.PENDING_CANCELLED,
    (_PENDING, _FIRING, Cause.SAMPLE): _E.FIRED,
    (_OK, _FIRING, Cause.SAMPLE): _E.FIRED,
    (_FIRING, _RESOLVING, Cause.SAMPLE): _E.RESOLVING_ENTERED,
    (_RESOLVING, _FIRING, Cause.SAMPLE): _E.RESOLVING_CANCELLED,
    (_RESOLVING, _OK, Cause.SAMPLE): _E.RESOLVED,
    (_FIRING, _OK, Cause.SAMPLE): _E.RESOLVED,
    (_PENDING, _PENDING, Cause.SAMPLE): _E.WINDOW_RESTARTED,
    (_RESOLVING, _RESOLVING, Cause.SAMPLE): _E.WINDOW_RESTARTED,
    (_PENDING, _OK, Cause.SERIES_DROPPED): _E.DROPPED,
    (_FIRING, _OK, Cause.SERIES_DROPPED): _E.DROPPED,
    (_RESOLVING, _OK, Cause.SERIES_DROPPED): _E.DROPPED,
}
```

Thirteen rows: ten a sample can cause, three a dropped series can. The
key holds the cause as well as the two phases, because `PENDING -> OK`
is two different edges: a sample below the threshold cancels the wait, a
dropped series ends it. Edges are named for what happened, not for the
pair of phases, so `OK -> FIRING` and `PENDING -> FIRING` are both
`FIRED`. Someone asking when an alert fired shouldn't need to know whether
the check had a debounce.

The two rows that keep the phase, `PENDING -> PENDING` and
`RESOLVING -> RESOLVING`, are `WINDOW_RESTARTED`. Only a check with
`max_gap` set takes them. A sample that arrives more than `max_gap` after
the previous one starts the running wait again at itself, with a count of
1, because nobody knows what the value did during the silence. The phase
stays the same, but the wait's start moved, and a later reader asking why
the alert fired late needs to see that.

Anything else is refused: `edge_of` looks the triple up and raises
`IllegalTransition` when there is no row, with a message such as
`OK -> RESOLVING caused by SAMPLE is not a series transition`. The code that computes the next phase is a `match` on the current one,
and it could drift away from the table. So `evaluate` asks the table about
every move it makes. A comment in `check.py` puts the price at one
dictionary lookup per sample.

## A finite machine with variables

A plain finite state machine (FSM) has states and labelled transitions,
and nothing else: where it is next depends only on where it is and what
arrived. gregoreo's debounce doesn't fit that. "Fire after 3 samples in a
row above 0.9" needs to remember how many it has seen. A plain FSM can do
that only by splitting `PENDING` into `PENDING_1` and `PENDING_2`, one
state per count, and a debounce of 30 seconds can't be done that way at
all: the time a wait started is a timestamp, not one of a few values.

An extended finite state machine (EFSM) keeps the finite part small and
adds variables. In the usual definition each transition then has a guard,
a condition on the variables that decides whether it is taken, and an
update, which sets the variables when it is. In gregoreo's
[check docs](https://github.com/tczerminski/gregoreo/blob/master/gregoreo/facts/docs/checks.md)
the mapping is explicit:

* the finite state is the phase, one of four;
* the variables are the window of a waiting phase (`since`, the data time
  of its first sample, and `count`, how many samples it holds) and
  `last_seen`, the time of the series' previous sample;
* the guards are `debounce`, `resolve_debounce` and `max_gap`. They decide
  which of the table's edges a sample takes; they never add one;
* the updates are what each sample does to the variables. One more sample
  on the same side adds one to `count`. A sample after a gap longer than
  `max_gap` sets `since` to its own time and `count` to 1. An edge into a
  waiting phase opens a window, and an edge out of one closes it.

The variables live in the state, one variant per phase, each carrying
only its own data. A `Pending` has a window; a `Firing` has none, and the
type checker refuses reading one off it. The guard is a few lines:

```python
# trimmed from Check._wait in check.py
def _held() -> bool:
    match debounce:
        case None:
            return True
        case Duration(ms):
            return now - since >= ms
        case Samples(n):
            return count >= n

if _held():
    return then(now)
return phase(Window(since, count), now)
```

Here is one series of a check with both kinds of guard, a count to fire
and a duration to resolve, fed twelve samples 10 seconds apart through a
real store. The diagram draws the six edges such a check can take: with
both debounces set and no `max_gap`, it can't go from `OK` straight to
`FIRING` or from `FIRING` straight to `OK`, and its window never restarts.

![gregoreo's check machine, drawn with the six edges a check with two debounces and no max_gap can take, driven by twelve real samples: OK, PENDING with a count of 1 and 2, cancelled by a dip, PENDING again to a count of 3, which fires; RESOLVING, cancelled by a sample above, RESOLVING again until 20 s of data time have passed, which resolves. Each edge is a fact in the WAL citing its sample.](/images/gregoreo-9/series-machine.svg)

The count climbs to 2, a dip to 0.3 cancels the wait, and the next
window starts again at 1. The third sample in a row fires. On the way
down, the first sample below opens a 20-second wait, a sample above
cancels it, and the next wait holds for 20 seconds of data time and
resolves. A sample that only adds to the count takes no edge and writes
no fact.

### Time comes only from samples

The duration guard is `now - since`, and both are sample timestamps.
[Part 2](/posts/gregoreo-checks-in-the-write-path/#time-comes-from-the-samples)
explains why a check reads no wall clock and what that costs. What it
didn't have is a test that holds the rule: the check code is held to an
import allowlist with no clock, no I/O and no randomness on it, so a check
that starts reading the time fails the build before it can make replay
differ from the live run.

### The variables stay bounded

An EFSM's variables can grow without limit if nothing stops them: a list
of samples in the window, say. gregoreo's don't. Whatever the debounce,
a series holds one phase, a window's start and count, and one timestamp.
A snapshot stores that as a fixed 23-byte struct. The count is a u32 that
saturates at 2^32 − 1: a `Duration` window keeps counting for as long as
the value holds, and saturating changes no decision, since the largest
count a debounce may ask for is that same number. The draft of the
planned check language builds on this bound and counts the phase machine
as 4 cells of 8 bytes per series.

## Every edge is a fact

Each edge a sample takes becomes a `SeriesPhaseChanged`, and each alert
change an `AlertChanged`. Both go into the WAL in the same record as the
sample that caused them, and each names that sample's LSN. It is the same
kind of trace as part 6's, longer, to show every edge of the machine. This
is the run from the figure, read back from the log after the store
crashed:

```text
LSN  342  cause  317 (t= 10 s, 0.95)  PENDING_ENTERED     OK -> PENDING  Window(since=10000, count=1)
LSN  479  cause  454 (t= 30 s, 0.3)  PENDING_CANCELLED   PENDING -> OK  Window(since=10000, count=2)
LSN  574  cause  549 (t= 40 s, 0.95)  PENDING_ENTERED     OK -> PENDING  Window(since=40000, count=1)
LSN  711  cause  686 (t= 60 s, 0.95)  FIRED               PENDING -> FIRING  Window(since=40000, count=3)
LSN  764  cause  686  alert OK -> FIRING
LSN  880  cause  855 (t= 70 s, 0.4)  RESOLVING_ENTERED   FIRING -> RESOLVING  Window(since=70000, count=1)
LSN  975  cause  950 (t= 80 s, 0.95)  RESOLVING_CANCELLED RESOLVING -> FIRING  Window(since=70000, count=1)
LSN 1070  cause 1045 (t= 90 s, 0.4)  RESOLVING_ENTERED   FIRING -> RESOLVING  Window(since=90000, count=1)
LSN 1207  cause 1182 (t=110 s, 0.4)  RESOLVED            RESOLVING -> OK  Window(since=90000, count=3)
LSN 1260  cause 1182  alert FIRING -> OK
```

Eight edges and two alert changes from twelve samples. "Why did it fire
at 60 s?" is answered by the fact at LSN 711: a `FIRED` edge whose window
opened at 40 s and held three samples, caused by the sample at LSN 686.
The cancelled wait at LSN 479 is there too, with the window it abandoned,
so "why didn't it fire at 20 s?" has an answer in the log as well.
Because every edge is a fact, the phase between two facts is constant: a
reader of the log never has to work out what happened in between.

Today a decision cites one cause, its sample. When facts get several
causes ([part 6](/posts/gregoreo-log-at-the-heart/#facts-name-their-causes)
describes that direction, not built yet), their signatures are meant to
sit on the transition rows, where the `Cause` column already sits in the
check's table.

## The same code live and at recovery

A check changes state only in `apply`, the same code live and at
recovery, as [part 1](/posts/write-ahead-log-from-scratch/#one-log-many-views)
set up for every view of the log. What the machine adds is that a state
cut in the middle of a wait comes back in the middle of the same wait.
Cut the same run after the sixth sample, crash the store, and start a
fresh check on what the log holds:

```text
cut after 6 samples, live      {1: SeriesState.Pending(window=Window(since=40000, count=2), last_seen=50000)}
cut after 6 samples, recovered {1: SeriesState.Pending(window=Window(since=40000, count=2), last_seen=50000)}
```

The recovered check holds the same window with the same count, so the
next sample above fires it exactly as it would have fired the live one.

## An illegal edge is refused

A refused transition has to be visible, not swallowed. The test suite has
a check whose `_step` is deliberately broken: a sample above the
threshold moves `OK` straight to `RESOLVING`, a move no row allows. In a
real store:

![A check whose step proposes OK to RESOLVING, a move the transition table has no row for: evaluate raises IllegalTransition, nothing is recorded for the series, which stays OK, and the store writes CheckQuarantined at LSN 332 naming the failing sample at LSN 307.](/images/gregoreo-9/refused.svg)

`evaluate` asks the table, gets no row, and raises `IllegalTransition`.
It is a `ValueError`, so the store handles it the way it handles any
check that fails: it writes a `CheckQuarantined` fact naming the check's
identity, the sample at LSN 307 and the error. No phase change is
recorded, and the series stays `OK`. A move nobody drew never reaches the
log. Since part 2, where a quarantine wasn't written down and a restart
brought the check back, quarantine has become a fact that holds across
restarts ([part 6](/posts/gregoreo-log-at-the-heart/#derived-files-and-problems-as-facts)).

The same rule holds where state comes back from disk. The snapshot
decoder refuses an `OK` state that carries a window:

```text
MalformedState: threshold state's window does not fit phase OK
```

Its comment gives the reason. A `PENDING` state without a window would
decode fine and then crash on the next sample under a duration debounce
(`now - None`); refusing it at decode puts the error where the bad bytes
are.

## deliver: two machines and one `step`

The `deliver` process follows the
[audit](/posts/gregoreo-log-at-the-heart/#the-audit-the-log-to-explain-from)
and appends each notification to a journal file. It has two lifecycles,
and each one's states, events and table sit inside the class whose state
they are, for the reasons
[part 7](/posts/gregoreo-inner-types-and-closures/#a-classs-state-lives-in-the-class)
gives. The deliverer is `RESUMING`, `FOLLOWING`, `STOPPED` or `FAILED`,
and its table has six rows:

```python
# trimmed from gregoreo/deliver/application/deliverer.py
TRANSITIONS = MappingProxyType(
    {
        (State.RESUMING, Event.POLLED): State.FOLLOWING,
        (State.FOLLOWING, Event.POLLED): State.FOLLOWING,
        (State.RESUMING, Event.STOP_ASKED): State.STOPPED,
        (State.FOLLOWING, Event.STOP_ASKED): State.STOPPED,
        (State.RESUMING, Event.FAILED): State.FAILED,
        (State.FOLLOWING, Event.FAILED): State.FAILED,
    }
)
```

Both machines move only through one function, `step`, which is a
dictionary lookup that raises `IllegalTransition` for a missing pair.
`STOPPED` and `FAILED` have no rows out, so they are final by
construction: nobody wrote "if stopped, return".

`FAILED` is fail-stop. A sink that raised may or may not hold the
notification (a journal line written, its sync failed), and handing on
the next one could leave a gap or a reordering. So the error propagates,
the machine is `FAILED`, and the remedy is a restart, which resumes after
the last complete line in the journal.

The journal's tail is the second machine: `EMPTY`, `COMPLETE`, `TORN`
(a last line with no newline, left by a kill mid-write) and `UNSYNCED`.
Here is a run of the real deliverer and journal over a scripted audit, a
test fake that hands out two notifications, with every call of `step`
drawn in the order it was made: a journal left torn by a kill, a
deliverer over it, three polls, a stop, and a poll after the stop.

![deliver's two machines stepped by real calls over a scripted audit, in the order step was called: the journal's torn tail is sealed at open; the deliverer starts in RESUMING, the first poll moves it to FOLLOWING and later ones keep it there; each notification takes the journal's tail COMPLETE to UNSYNCED and back once synced; stop() moves the deliverer to STOPPED, and a poll after it is refused with IllegalTransition.](/images/gregoreo-9/deliver.svg)

The torn line was a fragment cut before its closing brace, so it isn't
a notification. The journal seals it with a newline at open (`TORN ->
COMPLETE`) and resumes from the start. Two polls brought a notification
each, and `notify` stepped the tail to `UNSYNCED` before writing a byte,
then back to `COMPLETE` once the line was synced. Had the write or the
sync failed, the tail would have stayed `UNSYNCED`, every later `notify`
would be refused, and only reopening the file, which reads the real tail,
could tell what is in it. (The figure lights a state when `step` returns
it; `Deliverer.state` itself changes when the poll is done.) The poll
after `stop()` was refused before the audit or the journal was touched:

```text
IllegalTransition: no transition from State.STOPPED on Event.POLLED
```

## The second look: a guard in the key

The fourth machine reads files `ingest` appends to, and decides what a
failed read means. A writer's restart cuts a torn write and appends again
inside the old size, so one read can see bytes that are gone a moment
later. Damage is believed only when a second look finds it at the same
place with the same verdict:

```python
# trimmed from gregoreo/facts/infrastructure/second_look.py
TRANSITIONS: Mapping[tuple[Look, Outcome, bool], Look] = {
    # (state, outcome, at the doubt's place with its verdict) -> state
    (F, Outcome.CLEAN, False): F,
    (F, Outcome.DAMAGED, False): D,
    (D, Outcome.DAMAGED, False): D,
    (D, Outcome.DAMAGED, True): S,
    # ... 10 rows in all; none leaves STOPPED
}
```

It is an EFSM too: `DOUBTING` keeps the place and the verdict of the read
that doubted, and the guard "same place, same verdict" is computed from
them. The guard's result is part of the table's key, so the table says
in one row that damage seen twice in the same place stops the follower,
and in another that damage somewhere else is a new doubt.

## Testing edge by edge

gregoreo tests that each table is the diagram someone meant to draw, in
three ways.

The first is literal. `tests/test_phases.py` writes the thirteen rows out
by hand and compares them with `TRANSITIONS`. It never imports the
expected table from the code, because a table compared with itself proves
nothing. Then it generates every other combination of two phases and one
of the three causes (the third, a config, never moves a series): 35 of
them, and checks each one is refused. `deliver`'s tests do the same for
both of its tables, and parse the Mermaid diagrams in its docs to check
that they draw exactly the rows in the code, no more.

The second is an equivalence state machine, a Hypothesis
`RuleBasedStateMachine`. It drives the real `Check` with random samples
above and below the threshold, NaNs, gaps longer than any `max_gap`,
drops and restarts from a snapshot. Next to it runs a model of the
diagram written again from scratch: a phase, a `since`, a `count`, and
the rule for each sample. After every step the check must hold the
model's state, name the model's edge, and hand over exactly the model's
decisions.

```python
# trimmed from tests/test_phase_machine.py
@rule(step=st.integers(1, STEP))
def above(self, step: int) -> None:
    self._sample(step, ABOVE)

# in _sample, for each check and its model:
taken = None if math.isnan(value) else lane.expect(self.now, value > THRESHOLD)
assert after == m.state()
assert (None if edge is None else edge.name) == expected
assert decided == self._decisions(lane, was, taken, self.series)
event(f"row: {was.name} -> {m.phase.name} {expected or 'no fact'}")
```

Some rows are hard to reach by chance: `OK -> FIRING` needs a check with
no debounce, and `RESOLVING` comes up often only if firing needs no wait.
So four checks with different debounces watch the same series in every
run, and `event()` reports which rows the run reached. A local run is
random and its percentages move from run to run, so these are from a
derandomized one (`CI=1`, which loads the profile CI uses and draws the
same examples every time), 60 examples:

```text
* 56.67%, row: OK -> FIRING FIRED
* 56.67%, row: OK -> PENDING PENDING_ENTERED
* 45.00%, row: PENDING -> FIRING FIRED
* 33.33%, row: PENDING -> PENDING WINDOW_RESTARTED
* 30.00%, row: FIRING -> OK RESOLVED
* 30.00%, row: FIRING -> RESOLVING RESOLVING_ENTERED
* 30.00%, row: PENDING -> OK PENDING_CANCELLED
* 30.00%, row: RESOLVING -> FIRING RESOLVING_CANCELLED
* 16.67%, row: RESOLVING -> OK RESOLVED
* 10.00%, row: RESOLVING -> RESOLVING WINDOW_RESTARTED
* 30.00%, drop: out of FIRING
* 28.33%, drop: out of PENDING
* 3.33%, drop: out of RESOLVING
```

(Trimmed from 22 lines to the thirteen rows of the table: the others
count samples that took no edge, and restarts.) Every row shows up. The rarest
sample row, the window restart in `RESOLVING`, came up in 6 of the 60
examples, and a drop out of `RESOLVING` in 2. A row that no run reaches
would show up here as missing before it showed up as a bug.

The third way is the docs. The diagrams in the check docs are marble
diagrams, and a test runs them:

```marble
check:   threshold 0.9, resolve_debounce 2
value:   0.95  0.2     0.95  0.2     0.2  0.95
count:   .     1       .     1       .    .
phase:   FIRE  RESOLV  FIRE  RESOLV  OK   FIRE
notify:  ●     .       .     .       ○    ●
```

`tests/test_marble_docs.py` finds every `marble` block under the docs,
feeds the `value:` row to a real `Check` through the same `apply` the
store calls, and compares each expected row with what the check did. Nine
diagrams run this way. A diagram that drifts from the code fails the
build, and the failure names the file and the line of the wrong row.

## What isn't a machine, and what isn't built

Not every piece of state is a lifecycle. The HA leader of each cluster
([part 3](/posts/gregoreo-remote-write/#ha-pairs-one-leader-per-cluster-in-the-log))
is a table, cluster to leader and last-seen time, changed only through
`apply` and `observe` and replayed like everything else; it has no phases
to move between.

One lifecycle is older than the rule and still breaks it. Whether
delivery is failing is one boolean read from the problems projection,
with two `if`s that write `DeliveryFailing` when a round fails while no
problem is open and `DeliveryRestored` when one succeeds while it is.
The code's docstring calls it a two-state machine, and ADR 0048 lists it
among the lifecycles, but it has no `Enum`, no table and nothing to
refuse. Both edges are facts, so a failing delivery can be explained, but
no table says which moves exist, and no equivalence machine checks the
code against a model of them. Its rewrite as an explicit machine is scheduled on the unmerged
`audit-fixes` branch and isn't built yet.

Some lifecycles are planned and not built. ADR 0048 lists alerts with
escalation, silences, quarantine and re-arm. Quarantine today is a
one-way fact. A check's state on the pages (`live`, `quarantined`,
`dead`) is a read model derived from facts, not a machine, and there is
no re-arm: the way back is removing the check, restarting, adding it and
restarting again. The event-storming map draws escalation policies,
on-call schedules and overrides dashed, each planned as a machine whose
every transition is a fact, with escalations timed by wall-clock ticks
that `deliver` reports into the log. Silences have no design beyond that
list. And `deliver` doesn't report `Delivered` facts yet, so who was told
is in its journal, not in the WAL.

Code is on [GitHub](https://github.com/tczerminski/gregoreo).
