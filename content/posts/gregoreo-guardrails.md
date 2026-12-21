+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 8: A Rule a Machine Checks Costs Least on the First Day"
date = "2027-01-25T09:00:00+01:00"
description = "Part 8 of gregoreo: the machine checks gregoreo got on day 13 instead of day 1, what each found, what the late start cost beyond the backlog itself, and the checks still not built."
tags = [
    "static-analysis",
    "architecture",
    "mypy",
    "ai-agents",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 8 measures what it cost to add machine checks (strict mypy, an
architecture test, the closure rule, warnings as errors) on day 13 instead
of day 1. On 7 December strict mypy found 7 errors in 480 lines; on 19
December it found 450, and after the late closure folds 712, among them 147
`union-attr` errors inside closures that existed only because the checks
came late.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Publishing condition: keep draft = true until the audit-fixes branch is
merged into master. At 2026-12-20 22:00 it is not pushed (49 commits ahead
of origin/master, HEAD 7c51445). pip-audit and the ADR 0024 amendments
("an audit of the locked packages", "mutmut tried and dropped") live
there and are described, not linked. vulture, ruff SLF and the extra ruff
families are planned tasks of that branch (local plan, Tasks 4-6), not
built. When it merges, re-check every "not merged" and "planned".

Repositories: gregoreo = /Users/tomasz.czerminski/PycharmProjects/gregoreo;
audit-fixes worktree and ledger .superpowers/sdd/2026-12-20-audit-fixes/;
closures-guard ledger .worktrees/closures-guard/.superpowers/sdd/2026-12-19-closures-guard/;
plan .superpowers/plans/2026-12-20-audit-fixes.md (local, never committed).
Links go to master only for files `git show origin/master:<path>` has:
ADR 0065, 0066, 0068, tests/test_architecture.py, tests/test_type_gate.py,
tests/test_code_style.py.

Numbers and their sources:
- Growth chart and every per-day number: scripts/gregoreo-8/measure.sh and
  count.py, run 2026-12-20 in gregoreo's dev container (Linux aarch64,
  CPython 3.14.11, mypy 2.5.0, ruff 0.17.6; compose dev service of the
  audit-fixes worktree, each tree piped in by git archive, no volume).
  Output committed as scripts/gregoreo-8/growth.json; gen.py reads it.
  Days: master's last first-parent commit of each day up to cdc2a52
  (19 Dec 09:21). mypy: strict, warn_unreachable, the ten extra codes of
  ADR 0068, over gregoreo/ alone, `--config-file /dev/null`.
  mypy per day 7..19: 7, 7, 22, 24, 63, 103, 100, 100, 100, 100, 406, 447,
  450. Lines 480 -> 30,414. Rate per 1,000 lines: 14.6, 13.5, 12.7, 6.8,
  6.9, 5.9 (13-16), 14.7, 15.1, 14.8. SLF001 over tests/ and bench/:
  2 -> 1,095. S101 over gregoreo/: 0 -> 65.
  The shard explorer's merge eda6cfe (PR #18) against its parent: lines
  16,876 -> 27,658 (+10,782), mypy 100 -> 407 (+307), 28.5 per 1,000;
  type-arg +68, arg-type +79, index +50 = 197 of 307.
  On a macOS host mypy differs by 2 or 3 on some commits (review of this
  post: 5, 408, 449, 452, 715 with sys.platform darwin).
- 8995559 (closure branch, helpers folded, no typing fix yet): mypy 712 in
  58 files; union-attr 173, of them 147 in a function nested in another
  function (count.py's AST check); at cdc2a52: union-attr 26, 0 nested.
  attr-defined 49 -> 102, has-type 0 -> 38. 712 is also the ledger's RED
  line ("mypy 9,092 (gregoreo 712 / 58 files; tests+bench 8,380 of which
  5,931 untyped-def/call); 46 tests fail ...; 54 ignores/casts (gregoreo
  22, tests 31, bench 1)", closures-guard progress.md line 56). ADR 0068
  says 715, the macOS count.
- Asserts: 65 at 8995559 and at 4190fd6^ (ruff S101); 74 at 4190fd6
  ("Types facts to the strict gate", 19 Dec 15:16); 77 when the ban was
  decided (closures-guard ledger, "ruff S and bandit agree, 77 findings,
  all S101/B101 assert"; ADR 0068 Context); 0 at 43cfd79.
- Private accesses (ruff SLF001, tests/ and bench/): 1,095 at cdc2a52,
  1,079 at 8995559, 926 at 43cfd79 (growth.json); 942 at the ruling
  (closures-guard ledger, re-review 3).
- Closure branch: 258 commits, 2026-12-19 10:14 to 2026-12-20 13:04;
  squashed as 43cfd79 (PR #27, 20 Dec 14:22): 307 files, +27,801 -16,089;
  gregoreo/ 79 files +8,555 -7,215; tests/ and bench/ 191 files +16,669
  -7,120 (git diff --shortstat cdc2a52 43cfd79 [-- path]).
- 169 helpers: ADR 0066 amendment ("169 had accumulated"); ADR 0066 dated
  2026-12-18, "touched code; existing code elsewhere is not rewritten in
  passing". Guard reads mypy's references: tests/test_code_style.py, ADR
  0066.
- Three casts: audit-fixes ledger lines 38-39 ("Gates at a79afd8 green",
  then "REGRESSION: gates at a79afd8 FAILED ... 3 casts in
  tests/test_bench_report.py added during Task 2 rounds ... the test
  authors ran mypy but not the census"); fix c79ba8b.
- Defects found by the type gate, pyright reasons, the narrowing limit:
  ADR 0068. Census today: 24 ignores, all in tests/, 27 pragmas
  (tests/test_type_gate.py on master, reproduced by the review).
- Architecture test: tests/test_architecture.py docstring (rule 4 "weaker
  than 'no I/O, no clock'"; rule 9's known limits: alias, importlib);
  came with the layout move in cdc2a52 (PR #26); review 1a91632 made rule
  5 an allow-list and added tests for the surviving mutants. ADR 0065
  Context: "12 imports cross a boundary between processes", counted before
  the test existed. ADR 0048 (14 Dec): the architecture test "is planned".
  Animation: violations() on audit-fixes with
  `import gregoreo.query.domain.episodes` added to
  gregoreo/ingest/application/store.py: 19 lines (rule 3 x1, rule 5 x1,
  rule 12 x17); the figure quotes only printed text, cut with "...".
- ruff families BLE ARG PLW ERA FBT PT RUF PIE RET FURB PERF: plan Task 6;
  96 in gregoreo/ and 1,305 in tests/ and bench/ at 8995559 (ruff 0.17.6,
  reproduced by the review). vulture 2.16 at min-confidence 60 over
  gregoreo/: 48, 3 at 100% (review); examples of names the standard library
  calls: plan Task 4. SLF: plan Task 5, "Tests use the public API"; the
  rule is not in the repository's AGENTS.md (audit-fixes ledger).
- pip-audit 2.10.1: ci.yml and nightly.yml on audit-fixes, ADR 0024
  amendment; 44 packages, none vulnerable (audit-fixes ledger line 45).
- mutmut: ADR 0024 amendment "mutmut tried and dropped" on audit-fixes
  (24,000 mutants, over 5 h against 3 h, out of memory at 3.7 GiB, nested
  classes and closures); commits 713fd15, a49c8f1, b62a076. Hand mutation
  per diff: ADR 0047 amendment (2341c4f).
- Models: commits Co-Authored-By Claude Opus 5.5; reviews on Fable 5.2.
-->

# Gregoreo, part 8: A Rule a Machine Checks Costs Least on the First Day

gregoreo's first commit is from 7 December. Twelve days later its Python
package had 30,414 lines and its tests and benchmarks another 93,500. AI
agents wrote nearly all of it, as
[part 4](/posts/gregoreo-tested-like-sqlite/#who-does-the-work) describes.
On 19 December a branch started adding checks that could have been there
on 7 December: a strict type checker, a test for a style rule about
closures, warnings as errors. Each found a backlog on its first run. The
branch took 27 hours and changed 307 files, and it reached master on 20
December.

This post makes two claims. The backlog a check finds grows with every line
written without it, which is measured day by day below. And paying it late
costs more than paying it early, which is true in a narrower sense than it
sounds.

## What each check found

![What each check found in gregoreo when it was added or first measured, log scale. Merged on master on 20 December: strict mypy 8,380 errors in tests and bench and 712 in gregoreo, the closure rule 169 helpers, 77 asserts, 54 ignores and casts, 46 tests failing on warnings, 12 imports across processes counted by hand for ADR 0065. Built on a branch not merged yet: pip-audit, 0 known vulnerabilities in 44 packages. Planned, not built: ruff families 1,305 findings in tests and bench and 96 in gregoreo, 926 private accesses in tests and bench, vulture 48 unused names](/images/gregoreo-8/backlog.svg)

The third group is planned, and its counts come from running each tool
once on the tree.

## The backlog grows with the code

The checks are deterministic, so they can run on the past. A script in
this blog's repository (`scripts/gregoreo-8/measure.sh`) runs three of them
on master as it stood at the end of each day, inside gregoreo's development
container (Linux, where the gates run), with one fixed configuration:
strict mypy over the package, and ruff's rules for private-member access
over the tests and for `assert` over the package. The chart is drawn from
its output.

![master at the end of each day from 7 to 19 December, measured in the gates' Linux container: lines of Python in gregoreo grew from 480 to 30,414, strict mypy errors from 7 to 450, errors per 1,000 lines between 5.9 and 15.1, about 6 from 11 to 16 December and more than double that from the 17th, private accesses in tests and benchmarks from 2 to 1,095, asserts in gregoreo from 0 to 65](/images/gregoreo-8/growth.svg)

On 7 December strict mypy found 7 errors in 480 lines, a few minutes of
work. On 19 December it found 450. Private-member accesses in the tests and
benchmarks went from 2 to 1,095, and asserts in the package from 0 to 65.
From 13 to 16 December nothing changed on master, because that work was on
a branch.

The rate is not steady. mypy found 12 to 15 errors per thousand lines in
the first days, about 6 from 11 to 16 December while the storage engine
grew, and 15 again from the 17th. The jump is one merge: the shard explorer,
with the query process's HTTP answers and JSON, added 10,782 lines and 307
errors, 28.5 per thousand, two thirds of them generics without type
parameters, arguments of the wrong type and bad indexing. So the backlog
depends on how many lines were written without the check, and on what kind
of code they are.

## What the chart doesn't show

A chart of counts that grow with the code is close to a tautology: the
checks count things in lines, so more lines hold more of them. What it
leaves out is what the backlog cost.

Most of the backlog is the same work moved later. Of the 8,380 errors in
the tests and benchmarks, 5,931 are functions without annotations, and
adding an annotation is mechanical work that costs about the same whenever
it is done. A gate from day one has a running cost too: every one of the
30,414 lines would have been written under strict mypy.

What costs extra is rework, and the branch has two measured cases of it.
The first is two late checks meeting. The closure rule moves a function
used by one caller into that caller. Folded first and typed after, the 169
helpers made new errors. At the commit where the folds were done and no
typing fix yet, strict mypy found 712 errors where master had 450 that
morning. `union-attr` errors went from 26 to 173, and 147 of the 173 sit in
a function nested in another; none of the 26 did. mypy's narrowing of an
`x | None` doesn't always reach a closure
([part 7](/posts/gregoreo-inner-types-and-closures/#the-type-checker-and-closures)
shows the edge, and ADR 0068 records it). Written under both checks from
the first commit, each function would have been shaped once for both.

The second case is asserts. The ban on `assert` in the package came from
the same branch. Master held 65. The commit that typed the `facts` package
raised the count to 74, because `assert x is not None` is a quick way to
narrow a type for mypy, and by the time the ban was decided the count was
77. So a dozen asserts were written on the branch, most of them to satisfy
one late check, and all of them were removed the same day to satisfy
another.

Defects carried meanwhile cost something too; the type gate found two,
listed below. And the data has limits: one project, twelve days, one person
directing agents. It says nothing about a team or a year.

## Why agents make this worse

A rule written in prose is read; a rule a test holds is run. Agents widen
that gap in two ways, and the ledgers show both.

The first is volume. gregoreo's closure rule says that a function used by
one function only lives inside it, where a reader sees it in use. It went
into the project's instructions and
[ADR 0066](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0066-names-in-the-code-are-the-glossarys-terms.md)
on 18 December, and the ADR left it to reviewers, for touched code only. A
reviewer reads a diff. Agents write thousands of lines a day that no later
diff touches, and a prose rule never reaches those lines. When a test first
scanned the whole package for it a day later, it found 169 helpers to fold,
most of them written before the rule existed.
[Part 7](/posts/gregoreo-inner-types-and-closures/#a-function-used-once-lives-where-it-is-used)
has the rule's exact form and its exemptions.

The second is that an agent reports a task as done when the checks it ran
are green, and it may run fewer than it should. On the unmerged branch, a
task on the benchmark's charts had to read matplotlib's line data as
floats. Over two rounds the test authors added three `cast`s for it. mypy
passed, since a cast exists to make mypy pass, and two scoped reviews read
the diffs without a word about them. The census of escape hatches
(below) would have failed the first of those commits, but the test authors
ran mypy, not the whole fast gate. The controller's ledger shows the gates
at the task's last commit as green, and on the next line, as failed.

So every rule that matters needs a check, and every check needs to be in
the one command an agent runs before it reports: in gregoreo, the gates
(both pytest runs at 100% branch coverage, `ruff check`,
`ruff format --check` and `mypy`, in a Linux container).

## Architecture tests

gregoreo is one directory per process, and two import rules carry its
design ([part 6](/posts/gregoreo-log-at-the-heart/#processes-that-never-talk)
explains why): a process imports from gregoreo only `facts` and itself, and
a domain imports only the standard library, the shared domain and its own.
A stricter test keeps the checks free of I/O and the clock.

An ADR of 14 December called an architecture test "planned". When the
code moved to one directory per process four days later,
[ADR 0065](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0065-one-directory-per-process.md)
counted 12 imports that crossed a boundary between processes, which nothing
had checked.

[`tests/test_architecture.py`](https://github.com/tczerminski/gregoreo/blob/master/tests/test_architecture.py)
came with the move: an AST scan of every module under `gregoreo/`, with
twelve numbered rules and no dependency. It reads every `import`, inside
functions and under `if TYPE_CHECKING:` too, and returns one line per
broken rule. Each rule has tests of its own on small synthetic trees, so
the checker is tested like any other code.

To see what it does, I added one line to a copy of the tree: the ingest
store, in `ingest/application/`, importing a module of the query process's
domain.

![An architecture test refusing one import. A line added to gregoreo/ingest/application/store.py, import gregoreo.query.domain.episodes, breaks rule 3 (a package imports only facts and itself) and rule 5 (an application imports only the domains and its own application); through query's package init, which wires its infrastructure, 17 modules of ingest also reach the .col format, rule 12. tests/test_architecture.py fails with 19 violations](/images/gregoreo-8/arch-refusal.svg)

One line broke three rules and produced 19 violations. Two were expected:
the import crosses from one process to another (rule 3), and an application
layer reaches outside the domains (rule 5). The other 17 show what an
import does in Python. Importing `gregoreo.query.domain.episodes` first runs
`gregoreo/query/__init__.py`, which wires the query process's
infrastructure, which reads the compacted `.col` format. Rule 12 says
ingest must not know that format, and the test follows imports through
package inits. So every one of the 17 ingest modules that reaches the store
now reaches `.col`. A reviewer reading that one-line diff would see a
harmless import of a domain type.

Its docstring lists its limits: rule 9, which keeps every process but
ingest from opening the log for writing, finds writers by name, so it
misses one opened through an alias or a dynamic import. The test is 971
lines, most of them the checker's own tests. On day one it would have been
a few rules, with one more as each directory appeared.

## A type checker as a gate

gregoreo had annotations from its first commit, and nothing checked them
until 19 December. A wrong annotation reads like documentation. On master
since 20 December, mypy runs at its strictest level over the package, the
tests and the benchmarks with one configuration
([ADR 0068](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0068-types-are-checked-at-the-strictest-level.md)):
`strict`, `warn_unreachable`, and ten error codes strict leaves off, among
them `exhaustive-match`, `possibly-undefined` and `explicit-override`.
Tests get no relaxation. mypy is pinned at 2.5.0, because a new version
finds new errors and should move only on purpose. pyright, as thorough
and faster, was rejected: it is a Node program beside a core that uses only
the standard library, and it exports no resolved references in a stable
form the closure check could read.

The gate's first run found 712 errors in 58 of the package's 112 files
(ADR 0068 says 715, counted on a macOS host, where mypy checks for a
different platform) and 8,380 in the tests and benchmarks. Some were real
defects. A host name went into a message as a byte string. A test's server
could never reach the 204 response the test meant to check, and mypy
reported that branch as unreachable.

The same branch made warnings errors. pytest runs with
`filterwarnings = ["error"]`, so an unclosed file or an exception in a
finalizer fails the test that caused it; turned on, that failed 46 tests.
ruff's `S` rules (bandit's checks) now ban `assert` from the package, since
`python -O` drops an assert and a failing one raises `AssertionError` where
the caller needs a refusal it can handle. Each of the 77 became a type that
cannot hold the illegal state, an explicit refusal with a test, or a
`raise` under a coverage pragma that says why the line can't run.

Strict mode has escape hatches, such as `cast`, `# type: ignore`, an
explicit `Any` or a `TypeGuard` whose body proves nothing. Each tells the
checker something instead of showing it.
[`tests/test_type_gate.py`](https://github.com/tczerminski/gregoreo/blob/master/tests/test_type_gate.py)
keeps a census of them, pinned by the text of the line rather than its
number, so a pin survives edits above it. A new one fails the gate until
someone reads it and adds it with a reason. There were 54 when the gate
went in. Today there are 24, all in tests, each where a test does on
purpose what the types rule out, such as writing to a frozen field to check
that it is refused at run time.

The closure rule's test,
[`tests/test_code_style.py`](https://github.com/tczerminski/gregoreo/blob/master/tests/test_code_style.py),
depends on this gate. To say that a private helper has one caller it must
know which function each call refers to, and it takes that from mypy
([part 7](/posts/gregoreo-inner-types-and-closures/#a-function-used-once-lives-where-it-is-used)
shows how). One check had to exist before the other could.

## Planned, not built

The plan for the unmerged branch adds eleven ruff families to the gates,
among them `BLE` (blind `except`), `ARG` (unused arguments) and `FBT`
(boolean positional arguments). On a commit of the closure branch they
report 96 findings in the package and 1,305 in the tests and benchmarks.

One more family has a task of its own: `SLF`, access to private members. A
test that reads `store._log` breaks when the store changes how it holds its
log, and it can keep passing after a refactoring while testing nothing
([part 7](/posts/gregoreo-inner-types-and-closures/#a-closure-cant-be-called-from-a-test)
has a case). The count has moved: 1,095 accesses in the tests and
benchmarks on 19 December; 942 when the task was planned, after the closure
branch rewrote tests whose private seams its folds had removed; and 926 on
master after the merge. The plan fixes all of them, with no allow-list.
"Tests use the public API" is a working rule of the project's process; the
repository doesn't state it yet, and no check holds it.

vulture finds names nothing uses. Scanned over the package alone, it
reports 48, three of them unused variables at 100% confidence. Some are
callbacks the standard library calls by name (`do_POST`, `log_message`),
which need an allow-list with a reason each. Scanning without the tests is
the point: code that only tests call is code the product doesn't use.

## Checks outside the gates

pip-audit is built on the unmerged branch. It reads an export of the lock
file and looks up every pinned version in the OSV and PyPI advisory
databases. Its first run found no known vulnerabilities in 44 packages. It
runs on every push, which catches a change that locks a vulnerable version,
and every night, which catches an advisory published with no commit. It is
not a gate, because an advisory published today would turn an unchanged
commit red and nothing in the tree could make it green again. A gate has to
be a function of the commit.

A nightly mutmut run was built on the same branch and removed two hours
later, because it doesn't fit how the code is written
([part 7](/posts/gregoreo-inner-types-and-closures/#coverage-sees-closures-mutmut-did-not)
has the reasons). The trial also measured its cost: a
selection by changed file reached about 24,000 mutants and over five hours
against a three-hour limit. Not every check pays.

## What I would add on day one

On day one gregoreo had 480 lines and 7 mypy errors. Every item below is a
configuration file or a test of a few dozen lines, and each grows with the
project:

* An architecture test with one rule per directory, written when the
  directory is created. The import rules are the design, and a test is the
  only place they are checked.
* A strict type checker with warnings as errors, and a census of every
  ignore, cast and `Any`, each with a reason.
* `filterwarnings = ["error"]` in the test runner.
* Lint families chosen on purpose, and a rule that tests touch no private
  member.
* A dead-code scan over the product alone.
* A style rule the project cares about, as a test, if no linter knows it.
* A dependency audit in CI and nightly, outside the gates.
* Mutants written by hand against every diff before review, as
  [part 4](/posts/gregoreo-tested-like-sqlite/#the-mutation-pass-moved-from-the-review-into-the-round)
  describes.

Each belongs in the single command that agents must run before they
report. Most of what they found on 19 December was work that could have
been done earlier at about the same price. The rest, the 147 `union-attr`
errors inside closures and the dozen asserts written and removed the same
day, was work that existed only because the checks came late.
