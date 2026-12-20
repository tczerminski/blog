"""The worked example of part 6: one check, four samples, LSNs 170 to 752.

Runs in the gregoreo dev container (stdin, no volume):

    cd <gregoreo checkout> && docker compose --profile dev run --rm -T dev \
        uv run --locked python - < scripts/gregoreo-6/worked_example.py

It opens a store on a MemoryMedium (DiskMedium needs os.fdatasync, Linux
only) with the Refusing notifier every ingest uses today, appends the
samples 0.5, 0.95, 0.97 and 0.4 of cpu{host="a", job="api"} 15 s apart,
one append_batch and one deliver() each, then prints the WAL and the audit,
closes and reopens the store and checks that the audit reads back the same.
The WAL is read through a read-only TenantLog, the way verify reads it.
Expected: WAL entries at 170 245 283 325 350 420 445 498 543 674 699 752,
seven audit entries (170 325 420 420 543 674 674), identical after reopen,
and the size of each file on the medium.
The LSNs are byte offsets: they move if the check's name or labels change.
The notifier's tracebacks on stderr are the Refusing notifier working.
"""

import json
import pathlib
import tempfile

from gregoreo.facts.infrastructure.medium import MemoryMedium
from gregoreo.facts.infrastructure.tenant_log import TenantLog
from gregoreo.ingest import open_tenant_store
from gregoreo.ingest.application.config import load_config
from gregoreo.ingest.application.delivery import Refusing

config_dir = pathlib.Path(tempfile.mkdtemp())
(config_dir / "checks").mkdir()
(config_dir / "checks" / "cpu_high.json").write_text(
    json.dumps(
        {
            "type": "threshold",
            "name": "cpu_high",
            "matcher": {"job": "api"},
            "threshold": 0.9,
            "debounce": 2,
        }
    )
)

T0 = 1_797_800_000_000
now = [T0]
medium = MemoryMedium()
LABELS = {"__name__": "cpu", "host": "a", "job": "api"}

store = open_tenant_store(medium, load_config(config_dir), Refusing(), lambda: now[0])
for i, value in enumerate([0.5, 0.95, 0.97, 0.4]):
    now[0] = T0 + 15_000 * i
    print("batch", i, store.append_batch([(LABELS, now[0], value)]))
    store.deliver()
print(store.status_view())
audit = list(store.audit())
for entry in audit:
    print("AUDIT", entry)
store.close()

store = open_tenant_store(medium, load_config(config_dir), Refusing(), lambda: now[0])
print("audit identical after reopen:", list(store.audit()) == audit, len(audit))
print("quarantined:", store.quarantined)
store.close()

log = TenantLog(medium, read_only=True)
for _ in log.recover()[1]:
    pass
for recorded in log.replay(0):
    event = recorded.event
    print("WAL", recorded.lsn, type(event).__name__, "cause", recorded.cause, event)
log.close()

# What each file holds, in bytes: the WAL keeps every sample, the audit only
# the domain facts (no SampleAppended, no SeriesDefined).
for name in medium.names():
    print("FILE", name, medium.size(name))
