"""Generates the part-4 SVGs.

data.json: bytes computed by gregoreo's own column_codec in the dev container.
bars.json: the bar charts' numbers, with their sources.

Usage: python3 scripts/gregoreo-4/gen.py static/images/gregoreo-4

Every figure is 400 units wide with no text under 13 units. hugo-coder's
content column is 335 px at a 375 px viewport (2rem padding at a 10 px rem),
so the smallest text renders at about 11 px on a phone, and at its natural
400 px on a wide screen.

Animations play once and keep their last frame (fill-mode both): the closing
text never hides, and all motion ends within 5 s (WCAG 2.2.2 asks for a pause
control only beyond that). Reduced motion shows the last frame at once.
"""
import json
import sys
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape as esc

HERE = Path(__file__).parent
D = json.loads((HERE / "data.json").read_text())
B = json.loads((HERE / "bars.json").read_text())
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

W = 400
X0 = 16
# One role per colour across every chart: col = gregoreo's .col, sub = parts of
# gregoreo's bytes, seg = the WAL's .seg, vm = VictoriaMetrics. In both themes
# col is the strongest shade against the background.
THEMES = {
    "light": dict(bg="#ffffff", fg="#191919", muted="#595959", grid="#b3b3b3", box="#f4f4f4", hi="#fde3d2",
                  col="#a8440f", sub="#d9601c", seg="#f9a26c", vm="#8a8a8a"),
    "dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", grid="#5c5c5c", box="#2c2c2c", hi="#4a2f20",
                 col="#ffb07f", sub="#f47230", seg="#b4561f", vm="#8c8c8c"),
}
SANS = "'DejaVu Sans', 'Helvetica', 'Arial', sans-serif"
MONO = "'DejaVu Sans Mono', 'Menlo', 'Consolas', monospace"
STEP_S = 0.55  # seconds between two steps; 8 steps end at 4.4 s plus a 0.4 s fade


def svg(name, h, title, body_fn, steps=0):
    for theme, c in THEMES.items():
        anim = ""
        if steps:
            anim = ("@keyframes in{from{opacity:0}to{opacity:1}}"
                    + "".join(f".s{k}{{animation:in .4s ease-out {k * STEP_S:.2f}s 1 both}}" for k in range(steps + 1))
                    + "@media (prefers-reduced-motion: reduce){[class^=s],[class*=' s']{animation:none!important;opacity:1!important}}")
        style = (f"text{{font-family:{SANS};fill:{c['fg']}}}.m{{font-family:{MONO}}}.mu{{fill:{c['muted']}}}"
                 + "".join(f".{k}{{fill:{c[k]}}}" for k in ("col", "sub", "seg", "vm"))
                 + f".hl{{fill:{c['col']}}}" + anim)
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img">'
               f"<title>{esc(title)}</title><style>{style}</style>"
               f'<rect width="{W}" height="{h}" fill="{c["bg"]}"/>{body_fn(c)}</svg>\n')
        (OUT / f"{name}{'' if theme == 'light' else '-dark'}.svg").write_text(doc)


def t(x, y, s, size=14, cls="", anchor="start", weight="normal"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" '
            f'class="{cls}">{esc(str(s))}</text>')


def para(y, s, size=14, cls="", weight="normal", width=44, lead=19):
    """Wrapped text from y; returns (svg, y after the last line)."""
    out = ""
    for line in textwrap.wrap(s, width):
        out += t(X0, y, line, size, cls, weight=weight)
        y += lead
    return out, y


def g(cls, inner):
    return f'<g class="{cls}">{inner}</g>'


def fmt(n):
    return "" if n is None else f"{n:,}"


def head(c, y, cols):
    out = "".join(t(x, y, h, 13, "mu") for x, h in cols)
    return out + f'<line x1="{X0}" x2="{W - X0}" y1="{y + 7}" y2="{y + 7}" stroke="{c["grid"]}"/>'


def run(name, title, body, steps):
    _, h = body(THEMES["light"])
    svg(name, int(h + 4), title, lambda c: body(c)[0], steps)


# ---------- A. timestamps: delta of delta ----------
J = D["cpu_idle_jitter"]


def ts_body(c):
    out, y = para(26, "Timestamps: six samples of node_cpu_seconds_total (cpu 0, idle), 15 s corpus", 15, weight="bold", width=42)
    out += head(c, y + 8, [(X0, "timestamp (ms)"), (136, "delta"), (204, "delta of delta")])
    y += 40
    for i, r in enumerate(J["ts_trace"]):
        word = r["word"]
        dod = "(whole)" if i == 0 else ("(first delta)" if i == 1 else ("0" if word == 0 else f"{word:+d}"))
        strong = i > 1 and word != 0
        row = (t(X0, y, r["x"], 13, "m") + t(136, y, fmt(r["delta"]), 13, "m")
               + t(204, y, dod, 13, "m " + ("hl" if strong else ("mu" if i < 2 else "")), weight="bold" if strong else "normal")
               + t(X0 + 14, y + 18, f'zigzag {r["zigzag"]:,} → {r["bytes"]}', 13, "m mu"))
        out += g(f"s{i}", row)
        y += 44
    n = len(J["ts_stream_hex"].split())
    s, y2 = para(y + 6, f"{n} bytes for 6 timestamps, before zstd. A regular step is one 00 byte; "
                 "the last sample came 4 ms late, so its delta of delta is +4, still one byte (08).")
    s2, y3 = para(y2 + 6, "In the whole 4,096-sample block of this series, 3,138 of 4,094 steps are not zero.", 14, "mu")
    out += g(f"s{len(J['ts_trace'])}", s + s2)
    return out, y3


run("timestamps", "Delta of delta: six real timestamps 15 s apart take 13 bytes; every regular step is one 00 byte, a 4 ms late sample one byte 08",
    ts_body, len(J["ts_trace"]))

# ---------- B1. values: one exponent per block ----------
L = D["load1"]


def exp_body(c):
    out, y = para(26, "Values: the shortest decimal, then one exponent for the block (node_load1)", 15, weight="bold", width=42)
    out += head(c, y + 8, [(X0, "value"), (78, "decimal"), (196, "(m, e)"), (300, "at -2")])
    y += 40
    e = L["exponent"]
    for v, (m, x) in zip(L["values"], L["forms"]):
        special = x != e
        out += g("s0", t(X0, y, v, 13, "m") + t(78, y, f"{m} × 10^{x}", 13, "m"))
        out += g("s1", t(196, y, f"({m}, {x})", 13, "m " + ("hl" if special else ""), weight="bold" if special else "normal"))
        out += g("s2", t(300, y, m * 10 ** (x - e), 13, "m hl", weight="bold"))
        y += 26
    s, y2 = para(y + 8, f"0.1 alone needs only exponent -1. The block takes the smallest exponent its values need, -2 "
                 f"(zigzag byte {L['exponent_zigzag_hex']}), so every value is an integer at the same scale "
                 "and deltas between them mean something.")
    out += g("s3", s)
    return out, y2


run("value-exponent", "One exponent per block: node_load1's 0.21, 0.17, 0.13, 0.1, 0.15, 0.12 become mantissas 21, 17, 13, 10, 15, 12 at exponent -2",
    exp_body, 3)

# ---------- B2. values: mantissas, delta of delta ----------


def mant_body(c):
    out, y = para(26, "Mantissas of the same six samples: a counter at exponent -2", 15, weight="bold", width=42)
    out += head(c, y + 8, [(X0, "value"), (100, "mantissa"), (186, "delta"), (246, "delta of delta")])
    y += 40
    for i, (v, r) in enumerate(zip(J["values"], J["mant_trace"])):
        word = r["word"]
        row = (t(X0, y, v, 13, "m") + t(100, y, r["x"], 13, "m") + t(186, y, fmt(r["delta"]), 13, "m")
               + t(246, y, "(whole)" if i == 0 else (f"{word:+d}" if i > 1 else "(first delta)"), 13,
                   "m " + ("hl" if i > 1 else "mu"), weight="bold" if i > 1 else "normal")
               + t(X0 + 14, y + 18, f'zigzag {r["zigzag"]:,} → {r["bytes"]}', 13, "m mu"))
        out += g(f"s{i}", row)
        y += 44
    s, y2 = para(y + 6, "Values stream, 12 bytes:")
    s += t(X0, y2, J["values_stream_hex"], 13, "m")
    s3, y3 = para(y2 + 24, "Exponent 03, raw bitmap 00, then the mantissas. The counter grows about 1,480 a step, "
                  "so from the third value on each is a small correction of one byte.")
    out += g("s6", s + s3)
    return out, y3


run("value-mantissas", "A counter's mantissas as delta of delta: 459639.99 to 459713.94 grow about 1,480 a step, so from the third value each takes one byte; 12 bytes for 6 values",
    mant_body, 6)

# ---------- C. the block ----------


def block_body(c):
    out, y = para(26, "One block: count, timestamps, values, then one zstd frame", 15, weight="bold", width=42)
    bw, gap = 25, 2
    rows = [
        [("count", J["count_hex"].split(), "box"), ("timestamps", J["ts_stream_hex"].split(), "hi")],
        [("exponent", [J["exponent_zigzag_hex"]], "box"), ("raw bitmap", [J["bitmap_hex"]], "box"),
         ("mantissas", J["values_stream_hex"].split()[2:], "hi")],
    ]
    k = 0
    y += 6
    for parts in rows:
        i = 0
        for label, bs, fill in parts:
            start = X0 + i * (bw + gap)
            inner = ""
            for b in bs:
                x = X0 + i * (bw + gap)
                # Pale fill, coloured stroke, body-colour text: 14:1 light, 9.8:1 dark.
                inner += (f'<rect x="{x}" y="{y}" width="{bw}" height="26" rx="3" fill="{c[fill]}" stroke="{c["col"]}"/>'
                          + t(x + bw / 2, y + 18, b, 13, "m", "middle"))
                i += 1
            end = X0 + i * (bw + gap) - gap
            inner += f'<line x1="{start}" x2="{end}" y1="{y + 32}" y2="{y + 32}" stroke="{c["muted"]}"/>'
            if label == "raw bitmap":
                inner += t(start, y + 64, label, 13, "mu")
            elif len(bs) == 1:
                inner += t(start, y + 48, label, 13, "mu")
            else:
                inner += t((start + end) / 2, y + 48, label, 13, "mu", "middle")
            out += g(f"s{k}", inner)
            k += 1
        y += 76
    s, y = para(y + 16, f"{J['streams_len']} bytes of streams for 6 samples; the WAL held them in 6 × 25 = {J['raw_wal_bytes']}. "
                f"zstd makes this tiny block larger, {J['block_zstd_len']} bytes: a frame has a fixed cost.")
    out += g("s5", s)
    F = J["full4096"]

    def bar(y, label, n, cls, maxn=102400, width=196):
        wpx = max(2, width * n / maxn)
        return (t(X0, y + 15, label, 13) + f'<rect x="110" y="{y}" width="{wpx:.1f}" height="20" class="{cls}"/>'
                + t(110 + wpx + 6, y + 15, f"{n:,} B", 13, "m"))
    s, y = para(y + 14, "The whole first block of this series, 4,096 samples:", weight="bold")
    out += g("s6", s + bar(y - 4, "in the WAL", 4096 * 25, "seg"))
    out += g("s7", bar(y + 24, "streams", F["streams_len"], "sub"))
    s, y2 = para(y + 92, f"{F['zstd_len']:,} bytes: {F['bytes_per_sample']:.3f} bytes a sample, against 25 in the WAL.")
    out += g("s8", bar(y + 52, "after zstd", F["zstd_len"], "col") + s)
    return out, y2


run("block", "A block of 6 real samples is 26 bytes of streams; the full 4,096-sample block of the same series is 8,728 bytes of streams and 4,322 after zstd, 1.055 bytes a sample against 25 in the WAL",
    block_body, 8)

# ---------- D. compaction ----------


def compaction_body(c):
    out, y = para(26, "A closed segment becomes a .col (schematic)", 15, weight="bold")
    cls3 = ["col", "sub", "vm"]
    seq = [0, 1, 2, 0, 1, 2, 0, 2, 1, 0, 1, 2, 0, 1, 2, 0, 2, 1]
    sq = 20
    s, y = para(y + 4, "wal/<start>.seg: samples of all series in arrival order, one record per batch", 13, "mu", width=48, lead=17)
    segy = y
    s += "".join(f'<rect x="{X0 + i * sq}" y="{y}" width="{sq - 2}" height="18" rx="3" class="{cls3[k]}"/>' for i, k in enumerate(seq))
    s += "".join(f'<line x1="{X0 + i * sq - 1}" x2="{X0 + i * sq - 1}" y1="{y - 4}" y2="{y + 22}" stroke="{c["fg"]}" stroke-width="1.5"/>' for i in (0, 6, 12, 18))
    out += g("s0", s)
    s, y = para(y + 44, "1. A child process groups each series' samples into a block and encodes it.", 13, "mu", width=48, lead=17)
    for k in range(3):
        n = seq.count(k)
        s += "".join(f'<rect x="{X0 + k * 128 + i * sq}" y="{y}" width="{sq - 2}" height="18" rx="3" class="{cls3[k]}"/>' for i in range(n))
        s += t(X0 + k * 128, y + 34, f"series {k + 1}", 13, "mu")
    out += g("s1", s)
    s, y = para(y + 62, "2. It rebuilds every record from the blocks and compares them byte for byte with the .seg; a mismatch writes nothing.", 13, "mu", width=48, lead=17)
    out += g("s2", s)
    s, y = para(y + 10, "3. The writer thread appends wal/<start>.col, a slice at a time between batches, every record synced:", 13, "mu", width=48, lead=17)

    def box(x, yy, w, lab):
        return (f'<rect x="{x}" y="{yy}" width="{w}" height="28" rx="4" fill="{c["box"]}" stroke="{c["grid"]}"/>'
                + t(x + w / 2, yy + 19, lab, 13, "", "middle"))
    s += box(X0, y, 60, "head") + f'<rect x="{X0 + 66}" y="{y}" width="302" height="28" rx="4" fill="none" stroke="{c["fg"]}"/>'
    s += "".join(f'<rect x="{X0 + 72 + i * 30}" y="{y + 5}" width="26" height="18" rx="3" class="{cls3[i]}"/>' for i in range(3))
    s += t(X0 + 166, y + 19, "blocks, in 64 KiB records", 13, "mu")
    y += 34
    for x, w, lab in [(0, 110, "other records"), (116, 70, "frame"), (192, 70, "index"), (268, 100, "COL_END")]:
        s += box(X0 + x, y, w, lab)
    out += g("s3", s)
    s, y = para(y + 52, "4. Then the fact, in the active segment, synced:", 13, "mu", width=48, lead=17)
    s += (f'<rect x="{X0}" y="{y - 6}" width="{W - 2 * X0}" height="28" rx="4" fill="{c["hi"]}" stroke="{c["col"]}"/>'
          + t(X0 + 8, y + 13, "SegmentCompacted(start, end, size, hash)", 13, "m"))
    out += g("s4", s)
    s, y = para(y + 46, "5. Then the .seg is deleted. A crash before the fact keeps the .seg; after it, the .col.", 13, "mu", width=48, lead=17)
    s += f'<line x1="{X0 - 4}" x2="{X0 + 18 * sq + 2}" y1="{segy + 9}" y2="{segy + 9}" stroke="{c["fg"]}" stroke-width="2.5"/>'
    out += g("s5", s)
    return out, y


run("compaction", "Compaction: a child groups a segment's samples into one block per series and proves the result lossless; the writer appends the .col, then the SegmentCompacted fact, then deletes the .seg",
    compaction_body, 5)

# ---------- E. static charts ----------


def hbar_chart(name, title, heading, spec, maxv, note):
    def body(c):
        out, y = para(26, heading, 15, weight="bold", width=42)
        y += 2
        for row in spec["rows"]:
            if row is None:
                y += 14
                continue
            label, v, cls = row
            w = max(300 * v / maxv, 1.5)
            out += (t(X0, y, label, 13) + f'<rect x="{X0}" y="{y + 6}" width="{w:.1f}" height="18" class="{cls}"/>'
                    + t(X0 + w + 6, y + 20, f"{v:.2f}" if v >= 10 else f"{v:.3f}", 13, "m"))
            y += 46
        s, y = para(y + 4, note, 13, "mu", width=48, lead=17)
        return out + s, y
    run(name, title, body, 0)


hbar_chart("seg-vs-col", "A closed segment as a .col takes 1.135 bytes a sample against 25.11 in the WAL, 22 times less (8 MiB segments, real node_exporter data)",
           "Bytes per sample, the same segments in both forms (node_exporter, 1 s scrape)", B["seg_vs_col"], 28.0,
           "Prometheus v3.17.0 remote-writing node_exporter v1.13.1 (641 series) into gregoreo; ADR 0040.")

hbar_chart("vs-victoriametrics", "On the same samples a full-block .col takes 1.050 (15 s) and 0.947 (1 s) bytes a sample; rounding values to 12 digits saves 3 to 4% of the blocks; gregoreo's timestamps alone, 0.535 and 0.503, are more than all of VictoriaMetrics' storage, 0.459 and 0.407",
           "Bytes per sample on the same corpus, full blocks (4,088 samples a series)", B["gap"], 1.1,
           "VictoriaMetrics v1.158.0 (ADR 0041). Blocks, rounding and timestamps: gregoreo's column_codec over the same samples.")

hbar_chart("block-length", "Short blocks cost more: at 26 samples a series per segment a .col takes 5.254 bytes a sample, at 4,088 it takes 1.050 (15 s corpus)",
           "Bytes per sample against samples per series per segment (15 s corpus)", B["block_length"], 5.5,
           "641 series in smaller segments, a proxy for a tenant with many series; ADR 0041.")
print("ok")
