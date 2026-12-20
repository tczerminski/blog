"""Drives gregoreo's real check, deliverer and journal, and prints a JSON trace
that gen.py draws. Run inside gregoreo's dev container, fed on stdin. Compose
may print its image build to stdout first, so keep only the JSON:

  cd <gregoreo worktree> && docker compose --profile dev run --rm -T dev \
      uv run --locked python - < trace.py | sed -n '/^{/,$p' > trace.json
"""
import json
import sys
import tempfile
from pathlib import Path

from gregoreo.facts.domain.checks import Check, Duration, Samples, SeriesState
from gregoreo.facts.domain.checks.phases import IllegalTransition, SeriesPhase, edge_of

out = {}

# (a) one series through the check's machine, in a real memory store: the
# state after each append is the live check's, and the decisions are read
# back from the log, each with the LSN of the sample that caused it.
from gregoreo.facts.domain.checks import AlertChanged, SeriesPhaseChanged
from gregoreo.facts.infrastructure.medium import MemoryMedium
from gregoreo.ingest import open_memory_store
from tests.stores import memory_events

check = Check("cpu_high", {"__name__": "cpu"}, threshold=0.9,
              debounce=Samples(3), resolve_debounce=Duration(20_000))
medium = MemoryMedium()
store = open_memory_store(medium, [check], None, lambda: 0)
values = [0.2, 0.95, 0.95, 0.3, 0.95, 0.95, 0.95, 0.4, 0.95, 0.4, 0.4, 0.4]
steps = []
for i, v in enumerate(values):
    t = i * 10_000
    lsn = store.append({"__name__": "cpu", "host": "a"}, timestamp=t, value=v)
    [(sid, st)] = check.states().items()
    w = SeriesState.window_of(st)
    steps.append({"lsn": lsn, "t": t, "value": v, "phase": st.phase.name,
                  "window": None if w is None else [w.since, w.count],
                  "last_seen": st.last_seen, "facts": []})
by_lsn = {s["lsn"]: s for s in steps}
for r in memory_events(medium):
    if isinstance(r.event, SeriesPhaseChanged):
        by_lsn[r.cause]["facts"].append({"lsn": r.lsn, "edge": r.event.edge.name,
            "from": r.event.from_phase.name, "to": r.event.to_phase.name,
            "window": [r.event.window.since, r.event.window.count]})
    elif isinstance(r.event, AlertChanged):
        by_lsn[r.cause]["facts"].append({"lsn": r.lsn, "alert":
            f"{r.event.from_state.name} -> {r.event.to_state.name}"})
out["check"] = {"definition": check.definition(), "version": check.version, "steps": steps}

# (b) the refusals
refusals = []
for before, after in [(SeriesPhase.FIRING, SeriesPhase.PENDING), (SeriesPhase.OK, SeriesPhase.RESOLVING)]:
    try:
        edge_of(before, after)
    except IllegalTransition as e:
        refusals.append(f"{type(e).__name__}: {e}")
# a snapshot state OK-with-a-window, as bytes: refused by the decoder
bad = bytes.fromhex("00" "01" "e803000000000000" "03000000" "01" "b004000000000000")
try:
    SeriesState.decode(bad)
except ValueError as e:
    refusals.append(f"{type(e).__name__}: {e}")
out["refusals"] = refusals

# a check whose step makes a move the table lacks, in a real store: quarantined
from typing import override
from gregoreo.facts.domain import CheckQuarantined
from gregoreo.facts.domain.checks.phases import Window
class SkipsToResolving(Check):
    def __init__(self):
        super().__init__("skips", {"__name__": "cpu"}, threshold=0.5)
    @override
    def _step(self, current, sample):
        if current.phase is SeriesPhase.OK and sample.value > self.threshold:
            return SeriesState.Resolving(Window(sample.timestamp, 1), sample.timestamp)
        return super()._step(current, sample)

medium, bad_check = MemoryMedium(), SkipsToResolving()
store = open_memory_store(medium, [bad_check], None, lambda: 1_234)
store.append({"__name__": "cpu"}, timestamp=1, value=0.1)
failed = store.append({"__name__": "cpu"}, timestamp=2, value=1.0)
events = memory_events(medium)
[fact] = [r for r in events if isinstance(r.event, CheckQuarantined)]
out["quarantine"] = {"failed_lsn": failed, "fact_lsn": fact.lsn, "event": repr(fact.event),
                     "threshold": bad_check.threshold, "value": fact.event.cause.value,
                     "phase_facts": sum(isinstance(r.event, SeriesPhaseChanged) for r in events)}

# (c) the deliverer and the journal
from gregoreo.deliver.adapters.journal.journal import Journal
from gregoreo.deliver.application.deliverer import Deliverer
from gregoreo.deliver.domain.lifecycle import IllegalTransition as DeliverIllegal
from gregoreo.facts.domain.checks.base import Alert
from tests.deliver_fakes import ScriptedAuditSource, transition

# Every call of `step` in deliver is recorded as it happens: the real machines'
# own moves, read without changing them.
import gregoreo.deliver.adapters.journal.journal as journal_module
import gregoreo.deliver.application.deliverer as deliverer_module
moves = []
def recording(real):
    def step(table, state, event):
        try:
            after = real(table, state, event)
        except Exception:
            moves.append([type(state).__qualname__, state.name, event.name, "refused"])
            raise
        moves.append([type(state).__qualname__, state.name, event.name, after.name])
        return after
    return step
journal_module.step = recording(journal_module.step)
deliverer_module.step = recording(deliverer_module.step)

path = Path(tempfile.mkdtemp()) / "journal"
path.write_bytes(b'{"audit_offset":0,"audit_index":0,"lsn":1,"check":"hot"')  # torn by a kill
journal = Journal(path)
d_steps = [{"call": "Journal(path)", "deliverer": None, "tail": journal.tail.name,
            "last": journal.last_position()}]
source = ScriptedAuditSource([[((10, 0), transition(7))], [], [((20, 0), transition(9, Alert.State.OK))]])
deliverer = Deliverer(source, journal)
d_steps.append({"call": "Deliverer(source, journal)", "deliverer": deliverer.state.name, "tail": journal.tail.name})
for _ in range(3):
    n = deliverer.poll()
    d_steps.append({"call": "poll()", "notified": n, "deliverer": deliverer.state.name, "tail": journal.tail.name})
deliverer.stop()
d_steps.append({"call": "stop()", "deliverer": deliverer.state.name, "tail": journal.tail.name})
try:
    deliverer.poll()
except DeliverIllegal as e:
    d_steps.append({"call": "poll()", "refused": f"{type(e).__name__}: {e}", "deliverer": deliverer.state.name})
journal.close()
out["deliver"] = {"steps": d_steps, "moves": moves, "journal": path.read_text().splitlines()}

json.dump(out, sys.stdout, indent=2, default=str)
