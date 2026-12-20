"""The trace's samples through a real memory store: the decisions it records
in the WAL with the LSN of the sample that caused each, then a crash and a
restart with a fresh check, compared with the check that saw them live.
Run as trace.py is."""
from gregoreo.facts.domain import SampleAppended
from gregoreo.facts.domain.checks import AlertChanged, Check, Duration, Samples, SeriesPhaseChanged
from gregoreo.facts.infrastructure.medium import MemoryMedium
from gregoreo.ingest import open_memory_store
from tests.stores import memory_events


def cpu_high():
    return Check("cpu_high", {"__name__": "cpu"}, threshold=0.9,
                 debounce=Samples(3), resolve_debounce=Duration(20_000))


values = [0.2, 0.95, 0.95, 0.3, 0.95, 0.95, 0.95, 0.4, 0.95, 0.4, 0.4, 0.4]
medium, live = MemoryMedium(), cpu_high()
store = open_memory_store(medium, [live], None, lambda: 0)
for i, v in enumerate(values):
    store.append({"__name__": "cpu", "host": "a"}, timestamp=i * 10_000, value=v)
# memory_events reads what a restart recovers; `medium` dies there, as in a
# crash. crash() still copies its durable files, so the second restart below
# sees the same log.
samples = {}
for r in memory_events(medium):
    if isinstance(r.event, SampleAppended):
        samples[r.lsn] = r.event.sample
    elif isinstance(r.event, SeriesPhaseChanged):
        s = samples[r.cause]
        print(f"LSN {r.lsn:>4}  cause {r.cause:>4} (t={s.timestamp // 1000:>3} s, {s.value})  "
              f"{r.event.edge.name:<19} {r.event.from_phase.name} -> {r.event.to_phase.name}  {r.event.window}")
    elif isinstance(r.event, AlertChanged):
        print(f"LSN {r.lsn:>4}  cause {r.cause:>4}  alert {r.event.from_state.name} -> {r.event.to_state.name}")
recovered = cpu_high()
open_memory_store(medium.crash(), [recovered], None, lambda: 0)
print("live state      ", live.states())
print("recovered state ", recovered.states())
print("equal:", live.states() == recovered.states())

# The same, cut after the sixth sample, while the series waits to fire.
medium, live = MemoryMedium(), cpu_high()
store = open_memory_store(medium, [live], None, lambda: 0)
for i, v in enumerate(values[:6]):
    store.append({"__name__": "cpu", "host": "a"}, timestamp=i * 10_000, value=v)
recovered = cpu_high()
open_memory_store(medium.crash(), [recovered], None, lambda: 0)
print("cut after 6 samples, live     ", live.states())
print("cut after 6 samples, recovered", recovered.states())
