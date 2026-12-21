+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 4: Tested Like SQLite, by Agents That Don't Grade Their Own Work"
date = "2026-12-28T09:00:00+01:00"
description = "Part 4 of gregoreo: SQLite-style testing (full branch coverage, a power cut at every system call, fuzzed decoders) with AI agents doing the work, and why the agent that writes the tests must never be the one that writes the code."
tags = [
    "testing",
    "mutation-testing",
    "databases",
    "ai-agents",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 4 applies SQLite's way of testing (full branch coverage, a power cut
at each of 282 system calls, fuzzed decoders) to code written by AI agents,
with the tests and the code written by two separate agents. Where one agent
wrote both, reviews found 29 to 45% of their mutants alive; with a separate
test author and a mutation pass before review, 0 to 6.5%.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Publishing condition: keep draft = true until the audit-fixes branch is
merged into master. At 2026-12-20 it is not pushed (31 commits ahead of
origin/master 43cfd79). The benchmark counter-example, the axis-top
simplification, the three casts and the threshold fix live there, and so do
the ADR 0026 amendment (2026-12-20) and the ADR 0047 amendment / AGENTS.md
entry for the in-round mutation pass (2341c4f, 2026-12-20, "Amended
2026-12-20: a mutation pass in each round, and bench code by an
implementer"). When it merges, re-check that the text about "not merged
yet" and "doesn't show it yet" is still true.

Numbers and their sources (gregoreo repository unless said):
- Three ideas taken from SQLite (branch coverage, a failure at every write,
  fuzzed decoders); 8% of branches never ran; the fuzzer's first run found
  two bugs; MC/DC left out, mutation testing in its place: ADR 0024 (2026-12-10).
- "A refusal changes nothing" (a refused recovery leaves the medium byte for
  byte): AGENTS.md, Testing. Not in ADR 0024 and not from SQLite.
- 282 system calls in the power-cut sweep; the recover() bug and its fix
  (sync each non-strict file read; closed segments skipped); three
  directory-sync mutants; LazyFS: 15 cuts, a skipped directory sync passed
  them all; 20 kill -9 runs: ADR 0039.
- 194 cuts passed by a restart that lost a durable fact: docs/gotchas.md
  ("A crash sweep must pin which states are allowed").
- 8 of 30 mutants survived on a change whose code came first, among them
  dropped HTML escapes: ADR 0047 (2026-12-14). On master ADR 0047 gives
  mutation probes to reviewers only; the in-round pass is its amendment of
  2026-12-20 on audit-fixes (2341c4f).
- Roles and models: implementer and test-author commits carry the trailer
  "Co-Authored-By: Claude Opus 5.5" (git log origin/master..audit-fixes: 31
  of 31); no implementer changed a test: closures-guard ledger ("Implementer
  7c9bc4c: 22 of 24 folded; stopped", "none touches tests/"), audit-fixes
  ledger ("tests/ untouched (verified)"); reviews are "claude-fable-5-2" in the headers of rereview-3..6
  (closures-guard) and review-t1..t2r3 (audit-fixes); the stage A review of
  closures-guard was dispatched on opus (closures-guard ledger).
- In-round mutation pass: closures-guard ledger, "Ruling (process, from
  round 5)" (2026-12-19); audit-fixes ledger, "Process:" line and the note
  "Found by the blog part 4 review"; recorded in ADR 0047's amendment and
  AGENTS.md in 2341c4f (audit-fixes, 2026-12-20).
- 5 of 17 (4 survivors plus 1 killed only by a hang, counted as surviving),
  7 of 29, 9 of 30: closures-guard rereview-3.md, rereview-4.md,
  rereview-5.md. The ledger calls these "25-30%".
- 0 of 25 on fresh gregoreo/ code; 10 mutants in the checkers under tests/,
  2 survived (g21, g23); all 25 in config.py plus one annotation; p3 "only
  +inf marked" killed by the -1e400 test: closures-guard rereview-6.md.
- isfinite vs not isinf equivalent (c9), rewritten to isinf: closures-guard
  ledger, mutation pass round 5; gregoreo/ingest/application/config.py:154.
- 8 of 28 (29%), 14 of 35 (40%), 24 of 53 (45%, 21 in that wave's lines):
  audit-fixes review-t2.md, review-t2r.md, review-t2r2.md and ledger.
  Ruling to split bench code from its tests: audit-fixes ledger. Lesson that
  the task was framed as text: audit-fixes ledger ("Lesson: a task framed as
  text...").
- 4 of 23 in the test author's pass on 7128952 (2 pinned in c3cee8e, 2
  equivalent); the round's review 2 of 31 (6.5%), both at
  bench/charts.py:331: audit-fixes ledger and review-t2r3.md (range
  d8bae8e..8ade8ad). Round ruled the last of Task 2: audit-fixes ledger.
- median vs p99 equivalent mutant ("values = ys"), simplified in 8ade8ad:
  audit-fixes ledger; bench/charts.py:330-331 on audit-fixes.
- count == n vs count >= n kept: docs/gotchas.md ("A mutant that changes
  nothing observable is not a gap in the tests"), also on master.
- Closure rule decided 2026-12-18 (ADR 0066's date); first in AGENTS.md at
  cdc2a52 (2026-12-19); the scan found 169 at b729e1c (2026-12-19):
  closures-guard ledger, ADR 0066.
- Three casts in tests/test_bench_report.py: 1 in 608cc4e (t2r2.diff), 2 in
  ca9a9f3 (t2r3.diff), removed in c79ba8b; review-t2r2 "Not clean" on other
  grounds, review-t2r3 clean, neither flags the casts; "Gates at a79afd8
  green" followed by "REGRESSION: gates at a79afd8 FAILED ... the test authors
  ran mypy but not the census"; dispatches now name tests/test_type_gate.py:
  audit-fixes ledger.
- 2**53 + 3 and 9007199254740996.0 hashing to one version: found by
  closures-guard rereview-5.md, M5 (probe). Options, the refusal message:
  ADR 0026 amendment 2026-12-20 on audit-fixes. 6,192 exact thresholds, 0
  differ: review-t1.md (the reviewer's differential), audit-fixes ledger.
  The test author pinned 15 versions (d1a90e9). Mutation pass 21 mutants,
  15 killed, 6 equivalent; review 30 mutants, 1 survived, pinned in 0a2b467:
  audit-fixes ledger.
-->

# Gregoreo, part 4: Tested Like SQLite, by Agents That Don't Grade Their Own Work

[Part 1](/posts/write-ahead-log-from-scratch/) built a write-ahead log, and
[part 2](/posts/gregoreo-checks-in-the-write-path/) put alerting checks
into its write path. Everything in gregoreo rests on one promise: an
acknowledged sample is never lost, and a decision made from it can be
replayed and explained. That promise is worth as much as the tests behind
it.

The reference for storage that doesn't lose data is SQLite, and SQLite
publishes [how it is tested](https://www.sqlite.org/testing.html). I copied
what fits a Python prototype. Almost all of gregoreo's code and tests are
written by AI agents, though, and an agent writes tests as fast as it
writes code. It is just as happy to write tests that can't fail. What
keeps it honest here is a split of duties and a mutation pass.

## Who does the work

Every role in this post is an AI agent. A test author writes the tests and
an implementer writes the code; their commits carry Claude Opus 5.5 as
co-author. A reviewer reads each round and writes probes and mutants of
its own. Almost every review ran on Claude Fable 5.2, a different and
stronger model than the one that wrote the code. A controller agent hands
out the roles and keeps a ledger of what each round did and every ruling
it made. The rules it follows are mine, and so are the calls it brings back
to me.

The measurements below come from two branches on 19 and 20 December. The
first, which held closures and strict types in the gates, is merged. The
second is not merged or even pushed yet. The benchmark counter-example, the
threshold fix and the ADR amendment for the mutation pass are on it. Links go to master, so where
the second branch changes a document I describe the change instead.

## What "tested like SQLite" means here

[ADR 0024](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0024-tested-like-sqlite.md)
takes three ideas from SQLite's suite.

Branch coverage is 100%, and every `pytest` run fails below it. When this
was decided, 8% of the branches had never run. The gate runs twice, with
the fuzz tests and without them, so the 100% has to come from behaviour
tests and not from random bytes that happen to walk an error path.

A scenario that writes durably runs on a medium that fails at write 1,
then 2, then 3, once cleanly (nothing stored) and once torn (part of a
record left). After each failure a restart must see a consistent log.

Every decoder is fuzzed: any bytes give either exactly what was written or
a `WalCorrupted`, never another exception. The fuzzer's first run found
two bugs nobody had written an example for. A series definition with
invalid UTF-8 or unsorted labels raised `UnicodeDecodeError` or
`ValueError` instead.

The project added one rule of its own: a refusal changes nothing. A
recovery that refuses a damaged log leaves the medium byte for byte as it
was, and a test compares the bytes.

I left out MC/DC, because no maintained tool measures it for Python, and
out-of-memory injection, because Python has no reliable hook for it.
Mutation testing stands in for MC/DC.

## Each crash test sees a different kind of bug

[ADR 0039](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0039-the-disk-medium.md)
routes every system call the store makes through one interface. In tests
that interface is an in-memory POSIX filesystem with its own page cache,
for file data and for directory entries: a new file exists after a power
cut only if its directory was synced. A sweep cuts the power at system
call 1, 2, 3, and so on, through a scenario with segment rolls, retention
deletes and a catalog rewrite. That is 282 calls, each cut cleanly and
torn, and after each one every acknowledged sample must still be there.

The sweep found a real bug. A writer killed between its `write` and its
`fsync` leaves the record in the page cache. The restart's recovery read
that record as part of the log, built on it, and rolled to a new segment
because the old one was full. Nothing synced the old segment again, so a
later power cut left a hole between the two segments and a store that
could not start. Recovery now syncs every file it reads that was still
open for appends before trusting it. Closed segments were synced when they
closed and are skipped.

Two more layers run real processes, and each has a blind spot I didn't
expect. Twenty seeded `kill -9`s of a real `ingest`, some during recovery,
test its threads and signals. They can't see a missing `fsync` at all: the
kernel keeps a killed process's page cache, so unsynced data survives the
kill. LazyFS, a FUSE filesystem that can drop its cache, simulates a power
cut on a real kernel path, and a mutant that syncs only on segment roll
fails it. But LazyFS passes `create` and `unlink` straight through, so a
directory entry is durable the moment it's made. A mutant that skips the
directory sync passed all 15 of its cuts. Only the in-memory sweep catches
that mutant, along with the two other directory-sync mutants.

A crash test also has to say which states are allowed after the cut. A
two-phase sweep in [compaction](/posts/gregoreo-compression/) accepted any
consistent state after the second crash, and a restart that lost an
already durable fact passed all 194 cuts. Each phase may now only land at
or after what the previous phase proved durable.

## Coverage says a branch ran, not that a test would notice

Full branch coverage is a floor. It says every branch ran, and nothing
about whether a test would fail if the branch did the wrong thing.
Mutation testing asks that question: change the code a little (`>` into
`>=`, drop a call, swap two arguments), run the tests, and see whether any
of them fails. A mutant that survives is a change the tests can't tell
from the original.

![Two mutants, drawn as a sketch of six tests: replacing math.isinf(value) with value == math.inf in the config loader is killed by a test that loads -1e400; dropping the medians from the latency chart's axis top survives every test and is proven equivalent, because a median is never above its p99](/images/gregoreo-5/mutant.svg)

On a change whose code came before its tests, a mutation run found 8 of 30
mutants alive, among them dropped HTML escapes. Every line was covered.
The same author had written the tests right after the code, and they
pinned what had been built rather than what had been asked.

An agent that has just written a function writes tests whose expected
values it reads off that function. The tests pass at once, coverage
reaches 100, and the review sees green. Nothing in that loop is
independent of the code under test. It is the same reason a differential
test needs an oracle that wasn't derived from the implementation.

## Tests by a separate author

[ADR 0047](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0047-tests-by-a-separate-author.md)
splits the work between two agents.

The test author writes tests from the requirements and the interfaces,
never from an implementation. The tests are committed first and must fail
for the right reason, missing behaviour rather than an import error, and
the commit message records the failing output.

The implementer is a different agent. It makes the tests pass and may not
modify, delete, skip, `xfail` or weaken anything under `tests/`, nor the
coverage settings. The check is mechanical: `git diff --stat
<test-commit>..HEAD -- tests/` must be empty. A test that looks wrong goes
back to its author with evidence. A branch that no test covers goes back
too, as a question about the requirements ("what should happen here?")
instead of a test written to cover the code that exists.

![The two-agent round: the test author commits failing tests, a second agent makes them pass without touching tests/, the test author mutates that diff and pins or proves every survivor, and a reviewer on another model probes the round's fresh code](/images/gregoreo-5/two-agent-cycle.svg)

A wrong test costs a round trip, where a single author would have fixed it
in a second. That cost buys the independence: the test stays a separate
reading of what was asked, and the implementer can't turn a red test green
by weakening it. The rule doesn't rest on the implementer's good will. An
instruction can be read loosely when a gate is failing, and an empty diff
can't. Neither branch's ledger records an implementer changing a test. One
implementer stopped halfway through a refactoring and handed the work back,
because a test imported a function it was about to fold away.

Separation alone still left survivors. In three reviews in a row on the
first branch, 24 to 30% of the mutants on the round's fresh code survived
(5 of 17, 7 of 29, 9 of 30).

## The mutation pass moved from the review into the round

The response was to run mutation testing earlier and give it to the test
author. After the implementer finishes a round, the test author mutates the
implementer's fresh diff. Each survivor is either pinned by a new test,
RED first like any test, or proven equivalent. Only then does the round go
to review.

It began as a ruling in the project's ledger on 19 December. On 20
December it became an amendment to ADR 0047, which until then gave
mutation probes to reviewers only, with the matching line in the project's
agent instructions. Both are on the unmerged branch, so the ADR on master
doesn't show it yet.

The next review measured the same way as before. On the round's fresh code
in `gregoreo/` it wrote 25 mutants, and none survived. It counted the
scanners under `tests/` apart, code that the test author writes and tests
itself: 10 mutants there, 2 survived. Counted together it is 2 of 35. All
25 product mutants sat in one function of the config loader, plus one type
annotation, so this is one data point.

## The counter-example: one agent writing tests and code

The second branch gave a measurement of the opposite by accident, and it
is not a clean one. A task reworked the benchmark's latency chart. The
benchmark code lives outside `gregoreo/`, and the task was framed as a
change of text, so it never got the split. For three rounds the same agent
wrote the benchmark changes and their tests. Each review counted the
survivors, and the rate rose every round: 8 of 28 (29%), then 14 of 35
(40%), then 24 of 53 (45%). In the last round, 21 of the 24 survivors sat
in lines that round had written.

Then the controller gave the benchmark code to a separate implementer, and
the test author ran the in-round pass. That pass found 4 of 23 alive
(17%). It pinned two and proved two equivalent. The round's own review then
wrote 31 mutants, and 2 survived (6.5%), both in one line; those were
pinned too.

![Surviving mutants on each round's fresh code. Tests by a separate author: 5 of 17, 7 of 29 and 9 of 30 in three reviews, then 0 of 25 after the in-round mutation pass (2 of 10 in the scanners under tests/). One agent writing tests and code: 8 of 28, 14 of 35, 24 of 53. Roles split again: the test author's pass 4 of 23, that round's review 2 of 31. The threshold fix: 1 of 30](/images/gregoreo-5/survival.svg)

Three things changed at once in that fourth round. The roles were split.
The in-round pass ran on this task for the first time. And the change
shrank to one axis top, in a round already ruled to be the last of the
task. The code, the models (Opus 5.5 on every commit, Fable 5.2 for every
review) and the way reviews counted stayed the same. The 17% is the test
author's own count and the other rates are a reviewer's, so they are not
one series. One round against three proves nothing alone, but it points
the same way as the first branch.

Every number in the chart comes from these two branches, over two days.
The threshold fix at the bottom went through the split and the pass from
its first commit, and its review found 1 survivor in 30 mutants.

## An equivalent mutant is a proof

Some mutants survive because no input can tell them from the original.
They are equivalent, and the easy response is to mark them and move on.
The rule here is stricter. An equivalent mutant needs a proof, and the
proof usually says something about the code.

The config loader reads JSON numbers through a hook and marks one that
overflows to infinity, so the error can say "too large" instead of "wrong
type". The code asked `math.isfinite(value)`; a mutant replaced it with
`not math.isinf(value)`, and no test failed. The proof: the hook only ever
sees the text of a JSON number, and `float()` of that text is never NaN.
JSON has no NaN, and the tokens `NaN` and `Infinity` go to a different
hook. The two conditions differ only on a NaN that can't arrive, so the
code was handling an impossible case. It was rewritten to ask
`math.isinf(value)`, the case that can happen.

The latency chart picks the top of its axis from the largest value it
draws, and it took the maximum over both the medians and the p99s. A
mutant dropped the medians and survived. The proof is one line: a median
is never above the p99 of the same samples, so the medians can never raise
the maximum. The code takes the top from the p99s alone, with that
sentence as its comment.

A proof can also say "keep it". In a debounce window the mutant
`count == n` in place of `count >= n` survives and is equivalent, because
the count starts at 1, grows by one per sample and stops at `n`; the `>=`
stays because it states the rule ("at least n samples"), and the project's
gotchas file records why, so the next mutation run doesn't reopen it.

## A bug the probes found: one identity, two decisions

A check's identity is its name plus a version, a hash of its definition
([ADR 0026](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0026-config-from-the-repo-identity-and-config-applied.md)).
Change the threshold and it's a new check, so replay never credits one
check with another's decisions. The definition hashed `float(threshold)`,
while `evaluate` compared samples with the threshold as written. For almost
every threshold those are the same number. For an integer that a float
can't hold exactly, they aren't.

![Above 2^53 a float holds only every second integer, so 2**53 + 3 rounds to 9007199254740996.0: check x with the integer threshold and check x with that float hashed to one version, so one identity, yet a sample of exactly 9007199254740996.0 fired the first and not the second](/images/gregoreo-5/identity-collision.svg)

Above 2^53, a float holds only every second integer. The integer
`2**53 + 3` rounds to `9007199254740996.0`, so a check with that integer
threshold and the same check with that float threshold hashed to one
version, and so had one identity. A sample of exactly
`9007199254740996.0` is above the integer and not above the float. One
identity made two different decisions. Replay a log written under one
spelling with the config rewritten to the other, and the check meets
decisions its own definition would never have made.

A reviewer agent found it with a probe while checking a code comment that
said samples were "compared as floats". It built both checks, compared
their identities, and fed them the sample. The comment described what the
code was meant to do, and the probe showed it didn't.

One option was to compare and hash integers exactly, which adds a second
kind of threshold and a new version for every integer threshold in use.
Another was to round silently, so the check would decide on a number the
config doesn't say. The fix, on the unmerged branch, holds one float for
both, and the config refuses an integer it can't represent: `2**53 + 1` is
refused with `'threshold' 9007199254740993 is not exact as a float, the
nearest is 9007199254740992.0`, while `2**53` and `2**53 + 2` still load.
It comes with an amendment to ADR 0026 that records the three options and
lands with the branch. The review compared 6,192 exact thresholds before
and after the fix, and none changed its version.

## What it costs

Every change of behaviour is at least two commits by two agents, and a
wrong test costs a round trip. The fast gate runs mypy, the closure scan,
the census of type-checker escape hatches and coverage twice. What those
machine checks caught that reviews had let through, among it 169
single-use helpers and three casts that two reviews read past, is the
subject of
[part 8](/posts/gregoreo-guardrails/), and the closure rule is explained in
[part 7](/posts/gregoreo-inner-types-and-closures/#a-function-used-once-lives-where-it-is-used).
Real Prometheus and vmagent in containers
(the senders from [part 3](/posts/gregoreo-remote-write/)), the `kill -9`
runs and LazyFS run as slower suites of their own. A change with no
behaviour, such as docs, a comment or a rename, skips the split, and
deciding which changes have behaviour is itself a review question.

Writing a test costs an agent almost nothing, so agents write thousands of
them. Tests that read their expected values off the code are worth little
however many there are. On these two branches, where one agent wrote both
the tests and the code, reviews found 29 to 45% of their mutants alive. With
a separate test author and no pass, they found 24 to 30%. With the mutation pass
added before the review, reviews found 0 to 6.5% in the code under test
(the 0% is 25 mutants in one function and one annotation, so one data
point);
the test author's own scanners, which it writes and tests itself, were the
exception at 2 of 10.
