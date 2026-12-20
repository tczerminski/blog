"""Bytes a sample when zstd compresses one frame over a group of series' blocks.

Runs inside gregoreo's dev container, from a gregoreo checkout (it reads the
committed corpora bench/corpus/node-15s.jsonl.zst and node-1s.jsonl.zst and
uses gregoreo's own column codec):

    perl -e 'alarm 900; exec @ARGV' docker compose --profile dev run --rm -T dev \
        uv run --locked python - < group_zstd.py

What it measures, and why the numbers are a best case:

* block streams only: per series a varint sample count, the encoded
  timestamps and the encoded values. No block head, no index, no segment
  head, no record framing; a whole .col is about 0.01 B/sample more;
* the first 4,088 samples of each series, one full block each, series in the
  corpus' label order;
* each corpus comes from one scrape target, so every series shares one
  timestamp column ("distinct ts columns 1"); a tenant with many targets has
  many columns, and a group frame finds less to share.

Output, per corpus:

    <corpus>: <series>, <samples>, distinct ts columns <n>
      today            one zstd frame per block (the format today)
      B shared column  each distinct timestamp column stored once, values per block
      C zstd group <g> one zstd frame over each group of g series' blocks
      D dict <k> KiB   one frame per block with a trained dictionary (dict counted)
"""
import struct
from pathlib import Path
from compression import zstd
from bench.corpus import read_corpus
from gregoreo.facts.infrastructure.column_codec import encode_timestamps, encode_values, varint
N = 4088
for name in ("node-15s", "node-1s"):
    c = read_corpus(Path(f"bench/corpus/{name}.jsonl.zst"))
    rows = []
    for s in c.series:
        t = list(s.timestamps[:N])
        v = [struct.unpack("<d", struct.pack("<Q", b))[0] for b in s.bits[:N]]
        rows.append((t, encode_timestamps(t), encode_values(v)))
    n = sum(len(r[0]) for r in rows)
    today = sum(len(zstd.compress(varint(len(t)) + ts + vs)) for t, ts, vs in rows)
    cols = {ts for _, ts, _ in rows}
    b = sum(len(zstd.compress(x)) for x in cols) + sum(len(zstd.compress(varint(len(t)) + vs)) for t, ts, vs in rows) + 4 * len(rows)
    out = [f"{name}: {len(rows)} series, {n} samples, distinct ts columns {len(cols)}",
           f"  today            {today / n:.3f} B/sample",
           f"  B shared column  {b / n:.3f}"]
    raw = [varint(len(t)) + ts + vs for t, ts, vs in rows]
    for g in (8, 64, 641):
        size = sum(len(zstd.compress(b"".join(raw[i:i + g]))) for i in range(0, len(raw), g))
        out.append(f"  C zstd group {g:<4}{size / n:.3f}")
    for ds in (16384, 65536):
        d = zstd.train_dict(raw, ds)
        size = len(d.dict_content) + sum(len(zstd.compress(r, zstd_dict=d)) for r in raw)
        out.append(f"  D dict {ds // 1024:>3} KiB    {size / n:.3f}  (dict {len(d.dict_content)} B)")
    print("\n".join(out))
