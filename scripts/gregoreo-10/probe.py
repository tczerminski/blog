"""Writes a few samples through gregoreo's real writer and prints the bytes as JSON.

Runs inside gregoreo's dev container, from a gregoreo checkout:

    perl -e 'alarm 900; exec @ARGV' docker compose --profile dev run --rm -T dev \
        uv run --locked python - < probe.py | tail -1 > data.json

A: two remote-write-sized batches of three samples into a fresh store on a
DiskMedium (64 MiB segments), the active segment's records as written; then
the file cut 10 bytes short (a crash inside the last write, simulated) and the
store opened again, which recovers it.
B: 60 batches of the same three series into 2 KiB segments, so segments roll;
the oldest closed segment's records, and the `.col` that gregoreo's own
builder (compacted.build_from_path, what the compaction child runs) makes of it.
"""
import json
import os
import tempfile

from gregoreo.facts.infrastructure import compacted
from gregoreo.facts.infrastructure.disk_medium import DiskMedium
from gregoreo.facts.infrastructure.event_log import RecordType, decode_record, decode_segment_header
from gregoreo.facts.infrastructure.tenant_log import base_of
from gregoreo.facts.infrastructure.wal import HEADER_SIZE, parse_records
from gregoreo.ingest import open_tenant_store
from gregoreo.ingest.application.config import Config, Retention
from gregoreo.ingest.application.delivery import Refusing

T0 = 1_766_200_000_000
SERIES = [{"__name__": "node_load1", "instance": "a"},
          {"__name__": "node_load1", "instance": "b"},
          {"__name__": "up", "instance": "a"}]
VALUES = [[0.21, 0.17, 0.13, 0.1], [1.5, 1.25, 1.75, 2.0], [1.0, 1.0, 1.0, 1.0]]


def config(segment_size):
    return Config(Retention(ttl_ms=10**12), segment_size, ())


def scrape(k):
    return [(SERIES[i], T0 + 15_000 * k, VALUES[i][k % 4]) for i in range(3)]


def read(path):
    data = open(path, "rb").read()
    return data, parse_records(data, base_of("wal/" + os.path.basename(path)))


out = {}

# A
d = tempfile.mkdtemp()
with DiskMedium(d, base_of) as m, open_tenant_store(m, config(64 << 20), Refusing()) as s:
    out["a_lsns"] = [list(s.append_batch(scrape(k)).lsns) for k in range(2)]
seg = os.path.join(d, "wal", sorted(os.listdir(os.path.join(d, "wal")))[-1])
data, records = read(seg)
out["a_files"] = sorted(os.listdir(d))
out["a_records"] = [dict(lsn=lsn, type=RecordType(rt).name, len=len(p),
                         header_hex=data[lsn:lsn + HEADER_SIZE].hex(" "), payload_hex=p.hex(" "))
                    for lsn, rt, p in records]
size = os.path.getsize(seg)
with open(seg, "r+b") as f:
    f.truncate(size - 10)
with DiskMedium(d, base_of) as m, open_tenant_store(m, config(64 << 20), Refusing()):
    pass
out["a_torn"] = dict(size_before=size, size_torn=size - 10, size_after=os.path.getsize(seg))

# B
d = tempfile.mkdtemp()
with DiskMedium(d, base_of) as m, open_tenant_store(m, config(2048), Refusing()) as s:
    for k in range(60):
        s.append_batch(scrape(k))
names = sorted(os.listdir(os.path.join(d, "wal")))
out["b_segments"] = [[n, os.path.getsize(os.path.join(d, "wal", n))] for n in names]
first = os.path.join(d, "wal", names[0])
data, records = read(first)
header = decode_segment_header(records[0][1], records[0][2])
built = compacted.build_from_path(first, header.log_id, base_of("wal/" + names[0]))
out["b_seg_size"] = len(data)
out["b_seg_records"] = [[RecordType(rt).name, len(p)] for _, rt, p in records]
out["b_col_records"] = [[RecordType(rt).name, len(p)] for rt, p in built.records]
out["b_col_size"] = sum(HEADER_SIZE + len(p) for _, p in built.records)
col, at = [], 0
for rt, p in built.records:
    col.append((at, rt, p))
    at += HEADER_SIZE + len(p)
out["b_index"] = [dict(series=b.series_id, count=b.count, min_ts=b.min_ts, max_ts=b.max_ts,
                       min_value=b.min_value, max_value=b.max_value,
                       offset=b.offset, within=b.within, length=b.length)
                  for b in compacted.read_index(col).blocks]
out["b_seg_events"] = []
for lsn, rt, p in records:
    if rt == RecordType.EVENTS:
        for r in decode_record(lsn, rt, p):
            e = r.event
            out["b_seg_events"].append([int(e.series_id), e.sample.timestamp, e.sample.value]
                                       if type(e).__name__ == "SampleAppended" else [type(e).__name__])
print(json.dumps(out))
