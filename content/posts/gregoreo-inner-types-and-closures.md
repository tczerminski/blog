+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 7: A Closure Reads Its Names When It Runs"
date = "2027-01-18T09:00:00+01:00"
description = "Part 7 of gregoreo: why its Python nests a class's state inside the class and folds every single-use helper into its caller, what a test that enforces it found, and the traps of closures (late binding, nonlocal, shadowing, tests, mutation testing, mypy, pickling, cost), each with a runnable example."
tags = [
    "python",
    "closures",
    "code-style",
    "testing",
    "ai-agents",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

Part 7 explains two style rules in gregoreo's Python: a type that is one
class's state lives inside that class, and a function used by one function
lives inside it as a closure. The day after the rule was written, a test
found 169 helpers that broke it, and folding them met every trap of
closures, from late binding to pickling, each with a runnable example.

The [series start page](/gregoreo/) has a glossary of its terms and suggested reading orders.

<!--
Publishing condition: keep draft = true until parts 3 to 6 are published.
Everything linked below is on origin/master (b0efcec, after PR #27, 43cfd79).
One thing is on the unmerged audit-fixes branch only and is described, not
linked: mutmut was dropped on 2026-12-20 (commit 713fd15 removes the nightly
job and [tool.mutmut]; the ADR 0024 amendment that records why is on that
branch; the reasons: no mutants for methods of a class nested in a class, a
closure's mutants named after the outer, the source-reading tests excluded
from every run, see the gotcha "mutmut runs the tests on a rewritten copy of
the tree" at 18482e5). Hand mutation stays: ADR 0047 amendment 2026-12-20
("the test author mutates the implementer's diff", commit 2341c4f) and
AGENTS.md "Reviews". Re-check when audit-fixes merges.

Sources (gregoreo repository, audit-fixes worktree at 18482e5, unless said):
- The rule's text (inner types and closures; Alert.State, Check.State,
  Deliverer.State, Journal.Tail; `owed` stays at module level): AGENTS.md
  "Code style"; ADR 0066 Decision (date 2026-12-18). The review checklist
  (no duplicated parameter, nonlocal only for real accumulation, late binding
  guarded, phase comments, sibling closures): AGENTS.md "Reviews". Same text
  on origin/master.
- Alert.State: gregoreo/facts/domain/checks/base.py:105-132 (docstring quoted
  in part). Deliverer.State, Event, TRANSITIONS: gregoreo/deliver/application/
  deliverer.py:41-75. Journal.Tail: gregoreo/deliver/adapters/journal/
  journal.py:53-74. Check.State is `type State = Literal["live",
  "quarantined", "dead"]`: gregoreo/facts/domain/checks/check.py:104-107.
  ADR 0066 said "today's Section" becomes Check.State.
- 169 single-use helpers when the test was written: closures-guard ledger
  (progress.md, "Tests b729e1c: 169 violations"); ADR 0066 amendment
  2026-12-19 ("169 had accumulated"). Fable audit the same day: 172, 43
  files, 44 in chains up to depth 4 (TenantLog.recover), ~55 ns per
  closure, <0.5% per sample: ledger line "Fable audit (2026-12-19)". The
  ledger's "3,752 lines" has no unit and is not quoted.
- Stage A: 83 folds + 5 newly single-use; no nonlocal added anywhere; dropped
  vs kept parameters, `y` kept in _version_band, `from_lsn` kept: closures-
  guard stage-a-report.md. Chains as sibling closures, phase comments: ledger
  ruling line 9; ADR 0066 amendment.
- DecisionLedger._opened hidden by TenantLog._opened; twelve helpers found
  after overrides followed inheritance: ADR 0066 amendment 2026-12-20; ledger.
- Exemption counts (decorated 5, overridden by a test class 9, another module
  3, loose 2, module or class level 14, two callers 133):
  tests/test_code_style_scenarios.py, test_the_exemptions_are_counted.
- Reference resolution through mypy --export-ref-info, second checker,
  differential: ADR 0066 second amendment; tests/test_code_style.py docstring.
- Late binding cases: gregoreo/query/application/strips.py:202-205 (`y` read
  late on purpose, comment quoted); gregoreo/query/application/
  series_state.py:157-159 (`start`, `manifest` passed; comment quoted), found
  by closures-guard rereview-2.md M6 ("late binding through a match
  capture"); gregoreo/ingest/application/store.py:716 (`held` passed, comment
  quoted); gregoreo/__main__.py:421-425 (`lambda: live.newest()` before
  `live` is bound, comment quoted). ruff B023 and functools.partial:
  docs/gotchas.md "mypy's narrowing has edges the type gate meets" (on master).
- nonlocal: store.py:688-696 (`crossed`, comment quoted); __main__.py
  on_bound with `nonlocal bound`.
- The shadowing bug: commit a596e73 (2026-12-19) "With ready public, the
  local callbacks named ready called themselves instead of it"; ledger: "6
  main tests caught it".
- exit_with_parent: gregoreo/ingest/infrastructure/compactor.py:91-94
  (comment quoted); ledger rulings; stage-a-report.md.
- Monkeypatched private: commit 47830df (2026-12-19) message quoted
  ("patched the cache's segment flights ... the rival load never ran, and
  the tests passed without their scenario"). Seams of Compactor
  (executor_factory, clock, timer): compactor.py class docstring.
- 938 private-member accesses by ruff SLF001 at 18482e5 (926 in tests/, 12 in
  gregoreo/): measured with `uvx ruff@0.17.6 check --no-cache --select
  SLF001 --statistics`, 2026-12-20. Not a gate (pyproject.toml select list).
  942 when the rule was decided: the audit-fixes plan, "Tests use the
  public API (all 942 SLF001 hits)" (2026-12-20); part 8 uses the same 942.
  The rule "tests use the public API" is the project owner's working rule; it
  is not yet written in gregoreo's AGENTS.md.
- mutmut 3.10.0: mangle_function_name (x_ / xǁClassǁ) in
  mutmut/mutation/trampoline_templates.py; OuterFunctionProvider ("Link all
  nodes to the top-level function or method that contains them") and
  combine_mutations_to_source (only top-level functions and methods directly
  in a top-level class get trampolines) in mutmut/mutation/file_mutation.py.
  Probe run 2026-12-20 as the post says (empty src/ beside it; without it
  mutate_file_contents raises FileNotFoundError from _guess_source_paths),
  `uv run --no-project --python 3.14 --with mutmut==3.10.0`; output pasted.
  Mutants 1 and 2 of x_strip change `band` (lane / 20, lane * 21), mutant 3
  the outer's call (band(None)). Methods of classes nested in classes in
  gregoreo/: TenantLog.Leaders (__init__, check, agree),
  TenantLog.Compaction (__init__), Writer.Store (a Protocol, four stubs):
  AST count at 18482e5.
- mypy 2.5.0 (uv.lock) narrowing edge: docs/gotchas.md (on master); ledger
  ruling on narrowing in closures; run with `uvx mypy==2.5.0 --strict`.
- Cost: ADR 0066 amendment ("about 55 ns a closure, and Deciding.decide's
  under 0.5% of a sample's cost; the others are not measured"; outers listed;
  rare-branch closures; HABatch.decide and TenantLog.append_encoded inline);
  ADR says Deciding.decide's two (_deciding, _batch); the _WRITE_PATH pin in
  tests/test_code_style_scenarios.py is 3, counting the sort-key lambda.
  ADR 0022 (Python readable first).
- Long outers: TenantLog.recover 305 lines, 5 closures; TimeSeriesStore.
  __init__ 918 lines, 11 closures (AST at 18482e5); phase comments quoted from
  tenant_log.py:1390-1392 and store.py:410-413. Final review M5 named them:
  closures-guard final-review.md.
- Agents: commits a596e73 and 47830df and the branch's commits carry
  "Co-Authored-By: Claude Opus 5.5"; reviews are claude-fable-5-2 in the
  headers of closures-guard rereview-2..6 and the final review.
- Monkeypatch fix: 47830df "They now patch the column flights and assert the
  rival came first".
- Every Python example ran on Python 3.14 (macOS, uv), output pasted as printed;
  the pickle example's message is cut before " at 0x...", by the script.
-->

# Gregoreo, part 7: A Closure Reads Its Names When It Runs

gregoreo's Python is the reference implementation, written to be read
([ADR 0022](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0022-python-prototype-correctness-first-rust-later.md)).
Two style rules follow from that. A type that is one class's state lives
inside that class: an alert's state is `Alert.State`, an enum nested in
`Alert`, and the deliverer's states, events and transition table sit
inside `Deliverer`. A function used by one function only lives inside that
function, as a closure. The closure takes as parameters only what varies
per call, since a parameter that repeats the outer scope is a second name
for one value, and it uses `nonlocal` only where the outer function truly
accumulates.
[ADR 0066](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0066-names-in-the-code-are-the-glossarys-terms.md)
has the exact form of both rules, their exemptions and the review
checklist.

Reviewers hold the first rule, because whether a type is one class's state
is a judgment. A test holds the second. The rules were written down on 18
December, and a day later the test scanned the package and found 169
helpers that broke the closure rule. The test takes every reference from
mypy, so a helper can't hide behind a same-named method of another class,
and it exempts by rule, never by name: decorated functions, overrides, a
method a test class overrides, and anything called from two functions or
from another module. AI agents folded every one of the 169 on the same
branch: Claude Opus 5.5 wrote the code, and most reviews ran on Claude
Fable 5.2 ([part 4](/posts/gregoreo-tested-like-sqlite/#who-does-the-work)
has who does what). Why the closure rule needed a test at all is
[part 8](/posts/gregoreo-guardrails/)'s subject.

What I took from that refactoring is one fact about Python: a closure reads
the names it uses when it runs, not when it is defined. That is why a
folded helper needs no parameters and reads well. It is also behind the
subtlest traps the refactoring met. Two others, in mutation testing and in
pickling, come from a closure having no name outside its function.

## A closure reads its names when it runs

Here is the trap the rest of this post keeps returning to. Make three
closures in a loop, then call them:

```python
closures = []
for lane in ["versions", "states", "events"]:
    closures.append(lambda: lane)
print([c() for c in closures])

closures = []
for lane in ["versions", "states", "events"]:
    closures.append(lambda lane=lane: lane)
print([c() for c in closures])
```

```text
['events', 'events', 'events']
['versions', 'states', 'events']
```

![Three closures made in a loop over versions, states and events all point at one variable, lane, so called after the loop each returns events; with a default argument, lambda lane=lane: lane, each keeps the value of its own turn and they return versions, states, events](/images/gregoreo-7/late-binding.svg)

A closure does not copy `lane`. It holds the variable, and the loop has
moved it on by the time anyone calls. A default argument is evaluated when
the `def` or `lambda` runs, so each closure keeps the value of its own turn.
`functools.partial` does the same and doesn't add a parameter a caller
could pass by mistake. ruff's rule B023 flags a loop variable caught by a
lambda. It also flags a lambda handed to a function that calls it at once,
where late binding can't bite. The project's
[gotchas file](https://github.com/tczerminski/gregoreo/blob/master/docs/gotchas.md#mypys-narrowing-has-edges-the-type-gate-meets) recommends
`partial` there, since it binds the value and says so.

The same mechanism decides whether a folded helper needs its parameters,
so the project wrote it into
[ADR 0066](https://github.com/tczerminski/gregoreo/blob/master/docs/adr/0066-names-in-the-code-are-the-glossarys-terms.md) as a rule. A closure reads the outer
scope. It takes as parameters only what varies per call, and a value the
outer already holds is passed only where reading it late would read the
wrong one: the closure is defined in a loop, or it runs after a rebind. The
code says which case it is. The strip of an episode page draws version
bands while its `y` is the version lane's and moves `y` down afterwards:

```python
    # Reads the strip's `y` when called: the bands are drawn while it is the
    # version lane's, before the strip moves it down lane by lane.
    def _version_band(band: Span) -> tuple[str, str]:
```

The store's replay passes the snapshot it holds, with the reason:

```python
        # `held` is passed: the replay sets it to None once restored.
        def _restore(held: TimeSeriesStore.Held) -> tuple[int, list[Notification]]:
```

A reviewer found a subtler case in `query`'s series cache. A closure
defined before a `match` read `start` and `manifest`, which a
`case Rolled(start, manifest)` pattern binds later. It worked, because the
closure ran inside that arm, but correctness rested on the order of two
statements apart from each other. The fix passes them:

```python
        # `start` and `manifest` are passed: the match below binds them after
        # this def, and a closure reading them would depend on that order.
        def _roll(start: int, manifest: tuple[ManifestEntry, ...]) -> None:
```

Here is late binding written on purpose, in
`gregoreo/__main__.py`, where a page renderer needs the live shard before
the shard exists:

```python
                # ... its open alerts' FIRING ends at the live shard's newest sample,
                # asked at each render (after `live` is bound: no render runs
                # before a stream follows it).
                renderers = page_renderers(config_definitions(config).get, lambda: live.newest())
                live = opened.enter_context(
                    open_live_shard(data, config, args.cache_bytes, **renderers)
                )
```

The lambda names `live` one line before `live` is assigned. That is legal,
because nothing reads the name until a page renders.

## Coverage sees closures, mutmut did not

coverage.py counts a closure's lines and branches like any others, so the
100% branch gate covers them. A closure defined in a rare branch is built
only there, and covered only by a test that takes it.

mutmut, which the project had prepared to run every night over the
changed files, saw them worse. Version 3.10.0 rewrites each top-level function, and each
method directly in a top-level class, into a trampoline that calls
numbered mutated copies of it. A mutation inside a closure belongs to the
enclosing function. Here is a small module fed to it, saved as `probe.py`
beside an empty `src/` directory (without one, mutmut refuses to guess
where the code is) and run with
`uv run --no-project --python 3.14 --with mutmut==3.10.0 python probe.py`:

```python
from mutmut.mutation.file_mutation import mutate_file_contents

source = '''
class Deliverer:
    class State:
        def final(self):
            return self.value > 2

    def poll(self, owed):
        def notify(position):
            return position + 1
        return [notify(p) for p in owed]

def strip(lanes):
    def band(lane):
        return lane * 20
    return [band(n) for n in lanes]
'''
print("\n".join(sorted(mutate_file_contents("m.py", source).mutant_names)))
```

```text
x_strip__mutmut_1
x_strip__mutmut_2
x_strip__mutmut_3
xǁDelivererǁpoll__mutmut_1
xǁDelivererǁpoll__mutmut_2
xǁDelivererǁpoll__mutmut_3
```

Two of the three `x_strip` mutants change `band`, and the report names
them after `strip`. A survivor in a closure points at the outer function,
and you find the line from the diff. `State.final` gets nothing: mutmut
creates its mutations and then emits none, because a method of a class
nested in a class is not a top-level method. In gregoreo that left
`TenantLog.Leaders` unmutated, the class whose `check` and `agree` refuse a
log whose HA leader changes contradict it.

There was a third cost. mutmut runs the tests on a rewritten copy of the
tree, where every function is a trampoline, so the tests that read the
source instead of running it, the closure guard among them, failed on the
copy and had to be left out of every run. A tool that misnames closures,
skips nested classes and can't run the tests that hold the style was
weighed against the style, and on 20 December, before the nightly job
reached the main branch, the project dropped the tool, the job and its
configuration. Mutation testing itself stayed, by hand, in every round
([part 4](/posts/gregoreo-tested-like-sqlite/#the-mutation-pass-moved-from-the-review-into-the-round)
tells how it moved there).

## Pickling stops at a closure

`multiprocessing` with the spawn start method pickles what it sends to a
child, and pickle stores a function or class by its qualified name, which
the child imports. A nested class's name can be looked up from its module.
A closure's or a local class's, with `<locals>` in it, can't:

```python
import pickle
from enum import Enum

class Alert:
    class State(Enum):
        OK = "ok"
        FIRING = "firing"

def spawn_pool():
    def exit_with_parent():
        pass
    class Local:
        pass
    return exit_with_parent, Local()

print(pickle.loads(pickle.dumps(Alert.State.FIRING)))
closure, local = spawn_pool()
for thing in (closure, local):
    try:
        pickle.dumps(thing)
    except (pickle.PicklingError, AttributeError) as error:
        print(f"{type(error).__name__}: {str(error).split(' at 0x')[0]}")
```

```text
State.FIRING
PicklingError: Can't pickle local object <function spawn_pool.<locals>.exit_with_parent
PicklingError: Can't pickle local object <class '__main__.spawn_pool.<locals>.Local'>
```

The guard met exactly this. `_exit_with_parent`, the initializer of the
compactor's spawn pool, had one caller, `spawn_pool`, so the rule asked to
fold it. Folded, the pool could not start its child. The project did not
add an exemption by name. The function became public, with the reason
above it:

```python
# Public, not a closure in spawn_pool: spawn pickles the initializer by its
# qualified name and the child imports it from this module, so it is an entry
# point by contract, where a closure could not be pickled at all.
def exit_with_parent() -> None:
```

The same constraint shapes the compactor's interface: what the pool runs
is a module-level function with plain arguments.
