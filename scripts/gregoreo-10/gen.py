"""Generates the part-10 SVGs.

data.json: bytes written by gregoreo's own writer and compaction builder, made
by probe.py in gregoreo's dev container (see its docstring).

Usage: python3 scripts/gregoreo-10/gen.py static/images/gregoreo-10

Every figure is 400 units wide with no text under 14 units. The content
column is about 311 px at a 375 px viewport, so the smallest text renders at
about 11 px on a phone.

The two animated figures play once and keep their last frame. Each step fades
in, and an outline lights around it while it is the current step; the last
step's outline stays lit. Reduced motion, and any renderer without CSS
animation, shows the last frame: the base style is the final state.
"""
import json
import sys
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape as esc

HERE = Path(__file__).parent
D = json.loads((HERE / "data.json").read_text())
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

W = 400
X0 = 16
THEMES = {
    "light": dict(bg="#ffffff", fg="#191919", muted="#595959", grid="#b3b3b3", box="#f4f4f4", hi="#a8440f",
                  seg="#f9a26c", col="#a8440f", torn="#c0392b", ix="#8a8a8a", en="#3a3a3a",
                  s1="#7b3fa0", s2="#2f6db5", s3="#4f7d24"),
    "dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", grid="#5c5c5c", box="#2c2c2c", hi="#ffb07f",
                 seg="#93461a", col="#ffb07f", torn="#ff7a6b", ix="#8a8a8a", en="#dcdcdc",
                 s1="#d2a8f0", s2="#8cb8f0", s3="#a6d27a"),
}
SANS = "'DejaVu Sans', 'Helvetica', 'Arial', sans-serif"
MONO = "'DejaVu Sans Mono', 'Menlo', 'Consolas', monospace"
STEP_S = 0.8  # seconds per step; six steps end at 4.8 s


def svg(name, h, title, body, steps=0):
    for theme, c in THEMES.items():
        css = (f"text{{font-family:{SANS};fill:{c['fg']}}}.m{{font-family:{MONO}}}.mu{{fill:{c['muted']}}}"
               f".hl{{fill:{c['hi']}}}.tn{{fill:{c['torn']}}}.on{{fill:{c['bg']}}}"
               + "".join(f".f{k}{{fill:{c[k]}}}" for k in ("s1", "s2", "s3", "seg", "col", "box")))
        if steps:
            last = steps - 1
            css += "@keyframes in{from{opacity:0}to{opacity:1}}"
            for k in range(steps):
                css += f".s{k}{{animation:in .4s ease-out {k * STEP_S:.2f}s 1 both}}"
                if k < last:
                    # lit while current: off before, on during its step, off after
                    css += (f"@keyframes l{k}{{0%,{100 * k / steps:.2f}%{{opacity:0}}"
                            f"{100 * k / steps + 0.5:.2f}%,{100 * (k + 1) / steps:.2f}%{{opacity:1}}"
                            f"{100 * (k + 1) / steps + 0.5:.2f}%,100%{{opacity:0}}}}"
                            f".l{k}{{opacity:0;animation:l{k} {steps * STEP_S:.2f}s linear 1 both}}")
                else:
                    css += f".l{k}{{opacity:1;animation:in .4s ease-out {k * STEP_S:.2f}s 1 both}}"
            css += ("@media (prefers-reduced-motion: reduce){[class^=s],[class*=' s'],[class^=l]{animation:none!important}"
                    + "".join(f".l{k}{{opacity:0!important}}" for k in range(last))
                    + f".l{last}{{opacity:1!important}}" + "}")
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img">'
               f"<title>{esc(title)}</title><style>{css}</style>"
               f'<rect width="{W}" height="{h}" fill="{c["bg"]}"/>{body(c)}</svg>\n')
        (OUT / f"{name}{'' if theme == 'light' else '-dark'}.svg").write_text(doc)


def t(x, y, s, size=14, cls="", anchor="start", weight="normal"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" '
            f'class="{cls}">{esc(str(s))}</text>')


def para(y, s, size=14, cls="", weight="normal", width=46, lead=19, x=X0):
    out = ""
    for line in textwrap.wrap(s, width):
        out += t(x, y, line, size, cls, weight=weight)
        y += lead
    return out, y


def rect(x, y, w, h, fill, stroke="none", sw=1, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" {extra}/>')


def lit(k, c, y0, y1):
    """The outline that lights around step k, from y0 to y1."""
    return f'<g class="l{k}">{rect(6, y0, W - 12, y1 - y0, "none", c["hi"], 2, "rx=\"6\"")}</g>'


def g(cls, inner):
    return f'<g class="{cls}">{inner}</g>'


def strip(c, y, parts, total, h=22, x0=X0, width=W - 2 * X0, outline=False):
    """A file drawn to scale: parts = [(start, end, fill, label or '')]."""
    out = ""
    if outline:
        out += rect(x0, y, width, h, "none", c["fg"], 1, 'stroke-dasharray="4 3"')
    for a, b, fill, label in parts:
        x = x0 + width * a / total
        w = width * (b - a) / total
        out += rect(x, y, w, h, c[fill] if fill in c else fill, c["bg"], 1)
        if label:
            out += t(x + w / 2, y + 15, label, 14, anchor="middle", cls="", weight="bold")
    return out


# ---------- A. one request, one record; the torn tail ----------
A = D["a_records"]
EV = A[-1]
ENTRY = 25


def hexrow(h):
    return h.split()


def wal_body(c):
    out, y = para(26, "One batch becomes one record in a .seg, and a torn tail is cut at recovery", 15, weight="bold", width=44)
    # step 0: the request
    y0 = y
    y += 6
    s = t(X0, y + 12, "A batch of three samples at t = 15 s", 14, weight="bold")
    rows = [('node_load1{instance="a"}', "0.17"), ('node_load1{instance="b"}', "1.25"), ('up{instance="a"}', "1.0")]
    yy = y + 34
    for name, v in rows:
        s += t(X0 + 8, yy, name, 14, "m") + t(W - X0 - 8, yy, v, 14, "m", anchor="end")
        yy += 19
    y1 = yy - 6
    out += g("s0", s) + lit(0, c, y0, y1)
    # step 1: the header
    y = y1 + 14
    y0 = y
    hx = hexrow(EV["header_hex"])
    s = t(X0, y + 14, f"One EVENTS record: a 17-byte header", 14, weight="bold")
    fields = [("CRC", " ".join(hx[0:4]), "seeded with LSN, type"),
              ("LEN", " ".join(hx[4:8]), f"{EV['len']} bytes"),
              ("LSN", " ".join(hx[8:16]), f"{EV['lsn']} = its offset"),
              ("TYPE", hx[16], "3 = EVENTS")]
    yy = y + 36
    for name, h, mean in fields:
        s += t(X0 + 8, yy, name, 14, "mu") + t(X0 + 50, yy, h, 14, "m hl", weight="bold")
        s += t(X0 + 50, yy + 17, mean, 14, "mu")
        yy += 38
    y1 = yy - 14
    out += g("s1", s) + lit(1, c, y0, y1)
    # step 2: the payload
    y = y1 + 14
    y0 = y
    p = hexrow(EV["payload_hex"])
    s = t(X0, y + 14, f"Then the payload: 3 entries of {ENTRY} bytes", 14, weight="bold")
    yy = y + 36
    lsn0 = EV["lsn"] + 17
    s += t(X0 + 8, yy, f"LSN {lsn0}", 14, "mu") + t(X0 + 80, yy, " ".join(p[0:9]), 14, "m")
    s += t(X0 + 80, yy + 17, "type 0 (sample), series 1", 14, "mu")
    s += t(X0 + 80, yy + 36, " ".join(p[9:17]), 14, "m") + t(X0 + 80, yy + 53, "timestamp, ms", 14, "mu")
    s += t(X0 + 80, yy + 72, " ".join(p[17:25]), 14, "m") + t(X0 + 80, yy + 89, "float64 0.17", 14, "mu")
    yy += 114
    for k, (sid, v) in enumerate([(2, "1.25"), (3, "1.0")], start=1):
        s += t(X0 + 8, yy, f"LSN {lsn0 + k * ENTRY}", 14, "mu") + t(X0 + 80, yy, f"series {sid}, {v}", 14, "m")
        yy += 19
    y1 = yy - 6
    out += g("s2", s) + lit(2, c, y0, y1)
    # step 3: the file, one write and one sync
    y = y1 + 14
    y0 = y
    total = D["a_torn"]["size_before"]
    parts = [(r["lsn"], r["lsn"] + 17 + r["len"], "grid" if r["type"] != "EVENTS" else "seg", "") for r in A]
    parts[-1] = (parts[-1][0], parts[-1][1], "col", "")
    s = t(X0, y + 14, "One write, one fdatasync, then the answer", 14, weight="bold")
    s += strip(c, y + 26, parts, total)
    s += t(X0, y + 66, "0", 14, "mu") + t(X0 + (W - 2 * X0) * A[3]["lsn"] / total, y + 66, str(A[3]["lsn"]), 14, "mu", anchor="middle")
    s += t(X0 + (W - 2 * X0) * EV["lsn"] / total, y + 66, str(EV["lsn"]), 14, "mu", anchor="middle")
    s += t(W - X0, y + 66, str(total), 14, "mu", anchor="end")
    s2, yy = para(y + 88, f"Head and snapshot (grey), the first batch with three definitions, then this "
                  f"record: {total} bytes of wal/{'0' * 20}.seg", 14, "mu", width=45, lead=18)
    y1 = yy - 4
    out += g("s3", s + s2) + lit(3, c, y0, y1)
    # step 4: the crash
    y = y1 + 14
    y0 = y
    cut = D["a_torn"]["size_torn"]
    s, yy = para(y + 14, "A power cut inside that write, simulated: the file cut by 10 bytes", 14,
                 weight="bold", width=44)
    y = yy - 26
    parts4 = parts[:-1] + [(EV["lsn"], cut, "col", "")]
    s += strip(c, y + 26, parts4, total, outline=True)
    xc = X0 + (W - 2 * X0) * cut / total
    s += f'<line x1="{xc:.1f}" x2="{xc:.1f}" y1="{y + 20}" y2="{y + 54}" stroke="{c["torn"]}" stroke-width="2"/>'
    s2, yy = para(y + 72, f"The file ends at byte {cut}: the record says {EV['len']} bytes, "
                  f"{cut - EV['lsn'] - 17} of them are there.", 14, width=45, lead=18)
    y1 = yy - 4
    out += g("s4", s + s2) + lit(4, c, y0, y1)
    # step 5: recovery
    y = y1 + 14
    y0 = y
    after = D["a_torn"]["size_after"]
    s = t(X0, y + 14, f"Recovery: nothing valid follows, so cut at {after}", 14, weight="bold")
    s += strip(c, y + 26, parts[:-1], total, outline=True)
    s2, yy = para(y + 72, "After a real power cut the sync never returns, so no sender hears OK, and the "
                  "sender resends. Here the cut came after the sync; recovery can't tell, and cuts both. "
                  "A valid record after an invalid one would be corruption: the store would refuse to start.",
                  13, width=45, lead=18)
    y1 = yy - 4
    out += g("s5", s + s2) + lit(5, c, y0, y1)
    return out, y1 + 8


body_a = lambda c: wal_body(c)[0]
svg("wal-record", int(wal_body(THEMES["light"])[1]),
    "A batch of three samples becomes one EVENTS record at LSN 377: a 17-byte header "
    "(CRC, length 75, LSN 377, type 3) and three 25-byte sample entries at LSNs 394, 419 and 444, written "
    "and synced once. A power cut is simulated by cutting the file 10 bytes short; recovery finds nothing "
    "valid after the record and cuts the file back to 377 bytes.", body_a, steps=6)


# ---------- B. compaction: interleaved records to per-series columns ----------
EVS = [e for e in D["b_seg_events"] if len(e) == 3]
IDX = D["b_index"]
NAMES = {1: 'node_load1{instance="a"}', 2: 'node_load1{instance="b"}', 3: 'up{instance="a"}'}
CELL, GAP, PER_ROW = 14, 2, 22


def cells(c, x, y, sids):
    out = ""
    for i, sid in enumerate(sids):
        cx = x + (i % PER_ROW) * (CELL + GAP)
        cy = y + (i // PER_ROW) * (CELL + GAP)
        out += rect(cx, cy, CELL, CELL, c[f"s{sid}"])
    return out


def col_body(c):
    out, y = para(26, "Compaction: a closed segment's interleaved records become one block per series", 15, weight="bold", width=44)
    nrec = sum(1 for r in D["b_seg_records"] if r[0] == "EVENTS")
    # step 0: the .seg
    y0 = y
    s, yy = para(y + 14, f"A closed .seg, {D['b_seg_size']:,} bytes: {nrec} EVENTS records, "
                 f"{len(EVS)} samples in arrival order", 14, weight="bold", width=46)
    s += cells(c, X0 + 8, yy - 4, [e[0] for e in EVS])
    yy += 3 * (CELL + GAP) + 18
    for sid in (1, 2, 3):
        s += rect(X0 + 8, yy - 11, 12, 12, c[f"s{sid}"]) + t(X0 + 26, yy, f"series {sid}  {NAMES[sid]}", 14, "m")
        yy += 19
    y1 = yy - 6
    out += g("s0", s) + lit(0, c, y0, y1)
    # step 1: grouped
    y = y1 + 14
    y0 = y
    s = t(X0, y + 14, "The builder groups the samples by series", 14, weight="bold")
    yy = y + 26
    for sid in (1, 2, 3):
        n = sum(1 for e in EVS if e[0] == sid)
        s += cells(c, X0 + 8, yy, [sid] * n)
        yy += CELL + GAP
    s += t(X0 + 8, yy + 14, "22 samples each, timestamps and values in two columns", 14, "mu")
    y1 = yy + 22
    out += g("s1", s) + lit(1, c, y0, y1)
    # step 2: blocks
    y = y1 + 14
    y0 = y
    blk = next(r for r in D["b_col_records"] if r[0] == "COL_BLOCK")
    s, yy = para(y + 14, f"Each series is encoded as a block (part 4's codec), and the blocks are packed "
                 f"into one COL_BLOCK record of {blk[1]} bytes", 14, weight="bold", width=46)
    x = X0 + 8
    scale = (W - 2 * X0 - 16) / blk[1]
    for b in IDX:
        w = b["length"] * scale
        s += rect(x, yy - 4, w, 22, c[f"s{b['series']}"], c["bg"], 1)
        s += t(x + w / 2, yy + 36, f"{b['length']} B", 14, anchor="middle", cls="m")
        x += w
    y1 = yy + 44
    out += g("s2", s) + lit(2, c, y0, y1)
    # step 3: the .col layout
    y = y1 + 14
    y0 = y
    recs = D["b_col_records"]
    total = D["b_col_size"]
    s = t(X0, y + 14, f"The .col: {total} bytes, every part an ordinary WAL record", 14, weight="bold")
    parts, at = [], 0
    fills = {"COL_HEADER": "muted", "SEGMENT_HEADER": "grid", "SNAPSHOT": "grid", "SNAPSHOT_END": "grid",
             "COL_BLOCK": "col", "COL_RECORDS": "seg", "COL_FRAME": "seg", "COL_INDEX": "ix", "COL_END": "en"}
    for name, n in recs:
        parts.append((at, at + 17 + n, fills[name], ""))
        at += 17 + n
    s += strip(c, y + 26, parts, total)
    yy = y + 70
    head = sum(17 + n for name, n in recs if name in ("SEGMENT_HEADER", "SNAPSHOT", "SNAPSHOT_END"))
    lines = [("COL_HEADER", recs[0][1] + 17, "version, hashes", "muted"),
             ("segment head", head, "verbatim", "grid"),
             ("COL_BLOCK", blk[1] + 17, "the three blocks", "col"),
             ("RECORDS+FRAME", sum(17 + n for name, n in recs if name in ("COL_RECORDS", "COL_FRAME")),
              "definitions, batching", "seg"),
             ("COL_INDEX", next(17 + n for name, n in recs if name == "COL_INDEX"), "one entry a block", "ix"),
             ("COL_END", next(17 + n for name, n in recs if name == "COL_END"), "fixed size, last", "en")]
    for name, n, what, fill in lines:
        s += rect(X0 + 8, yy - 11, 12, 12, c[fill])
        s += t(X0 + 26, yy, name, 14, "m") + t(X0 + 196, yy, f"{n} B", 14, "m", anchor="end")
        s += t(X0 + 206, yy, what, 14, "mu")
        yy += 19
    y1 = yy - 6
    out += g("s3", s) + lit(3, c, y0, y1)
    # step 4: the index
    y = y1 + 14
    y0 = y
    s = t(X0, y + 14, "The index: where each block is and what it holds", 14, weight="bold")
    yy = y + 36
    s += t(X0 + 8, yy, "series", 14, "mu") + t(X0 + 70, yy, "n", 14, "mu") + t(X0 + 100, yy, "values", 14, "mu") \
        + t(X0 + 210, yy, "record, at, len", 14, "mu")
    yy += 20
    for b in IDX:
        span = (b["max_ts"] - b["min_ts"]) // 1000
        s += rect(X0 + 8, yy - 11, 12, 12, c[f"s{b['series']}"]) + t(X0 + 26, yy, b["series"], 14, "m")
        s += t(X0 + 70, yy, b["count"], 14, "m") + t(X0 + 100, yy, f"{b['min_value']:g} to {b['max_value']:g}", 14, "m")
        s += t(X0 + 210, yy, f"{b['offset']}, {b['within']}, {b['length']}", 14, "m")
        yy += 19
    s2, yy = para(yy + 4, f"Every block spans 0 to {span} s. A reader takes COL_END from the file's end, "
                  "follows it to the index, and reads only the blocks it needs.", 14, "mu", width=45, lead=18)
    y1 = yy - 4
    out += g("s4", s + s2) + lit(4, c, y0, y1)
    # step 5: proof and commit
    y = y1 + 14
    y0 = y
    s, yy = para(y + 14, "Before anything is written, the builder expands the .col back into the segment's "
                 f"{len(D['b_seg_records'])} records and compares them byte for byte. Then the writer appends "
                 "it, records SegmentCompacted, and deletes the .seg.", 14, width=46)
    y1 = yy - 4
    out += g("s5", s) + lit(5, c, y0, y1)
    return out, y1 + 8


svg("compaction-columns", int(col_body(THEMES["light"])[1]),
    f"Compaction of a real closed segment of three series: {len(EVS)} samples interleaved in arrival order across "
    f"{sum(1 for r in D['b_seg_records'] if r[0] == 'EVENTS')} EVENTS records ({D['b_seg_size']:,} bytes) are grouped "
    f"by series, encoded as three blocks of 50, 53 and 42 bytes packed into one COL_BLOCK record, and written as a "
    f"{D['b_col_size']}-byte .col whose index gives each block's series, sample count, value range and place.",
    lambda c: col_body(c)[0], steps=6)


# ---------- C. CQRS: write side, the log, read side ----------
def box(c, y, h, title, lines, fill="box"):
    out = rect(X0, y, W - 2 * X0, h, c[fill], c["grid"], 1, 'rx="6"')
    out += t(X0 + 12, y + 22, title, 14, weight="bold")
    yy = y + 44
    for ln in lines:
        out += t(X0 + 12, yy, ln, 14, "mu" if ln.startswith("(") else "")
        yy += 19
    return out


def arrow(c, x, y0, y1, label, anchor="start"):
    d = 6 if y1 > y0 else -6
    out = (f'<line x1="{x}" x2="{x}" y1="{y0}" y2="{y1 - d}" stroke="{c["fg"]}" stroke-width="1.5"/>'
           f'<path d="M{x - 5},{y1 - d} L{x + 5},{y1 - d} L{x},{y1} Z" fill="{c["fg"]}"/>')
    return out + t(x + 10, (y0 + y1) / 2 + 5, label, 14, "mu")


def cqrs_body(c):
    out, y = para(26, "The write side and the read side meet only in the files", 15, weight="bold", width=44)
    y += 4
    out += box(c, y, 140, "ingest: commands and checks", [
        "remote write, then the writer thread:",
        "validate, decide every check, append",
        "one record, one fdatasync, then OK",
        "(memory target: series + checks, no history)",
        "(target SLA: durable, sample to decision)"])
    y += 140
    out += arrow(c, 80, y, y + 40, "append only, the single writer")
    y += 40
    # the log
    out += rect(X0, y, W - 2 * X0, 156, c["bg"], c["fg"], 1.5, 'rx="6"')
    out += t(X0 + 12, y + 22, "the log on disk: wal/, catalog, audit.log", 14, weight="bold")
    segs = [(".col", "col"), (".col", "col"), (".col", "col"), (".seg", "seg"), (".seg", "seg")]
    x = X0 + 12
    w = (W - 2 * X0 - 24 - 4 * 4) / 5
    for i, (name, fill) in enumerate(segs):
        out += rect(x, y + 36, w, 30, c[fill], "none")
        out += t(x + w / 2, y + 56, name, 14, anchor="middle", weight="bold", cls="on" if fill == "col" else "")
        x += w + 4
    xh = X0 + 12 + 3 * (w + 4)
    out += f'<line x1="{xh}" x2="{xh + 2 * w + 4}" y1="{y + 76}" y2="{y + 76}" stroke="{c["fg"]}" stroke-width="1.5"/>'
    out += t(xh + w + 2, y + 92, "hot tail", 14, anchor="middle", weight="bold")
    out += t(X0 + 12, y + 92, "older: columns", 14, "")
    out += t(X0 + 12, y + 116, "about 1 B a sample", 14, "mu") + t(W - X0 - 12, y + 116, "25 B a sample", 14, "mu", anchor="end")
    out += t(X0 + 12, y + 140, "the active segment is the rightmost .seg", 14, "mu")
    y += 156
    out += arrow(c, 80, y, y + 40, "reads only: no lock, no request")
    y += 40
    out += box(c, y, 156, "query: explain pages and charts", [
        "follows the files, 200 ms between polls",
        "series cache: hot tail in RAM, older in LRU",
        "folds audit.log into a view of the shard",
        "a fresh read of the files is its oracle",
        "(planned: the Prometheus query API)",
        "(target SLA: bounded staleness)"])
    y += 156
    # staleness window
    y += 26
    out += t(X0, y, "Between them, the staleness window", 14, weight="bold")
    y += 22
    x0, x1 = X0 + 56, W - X0 - 70
    out += f'<line x1="{X0}" x2="{W - X0}" y1="{y + 14}" y2="{y + 14}" stroke="{c["grid"]}" stroke-width="1"/>'
    out += rect(x0, y + 4, x1 - x0, 20, c["seg"])
    out += f'<line x1="{x0}" x2="{x0}" y1="{y}" y2="{y + 28}" stroke="{c["fg"]}" stroke-width="2"/>'
    out += f'<line x1="{x1}" x2="{x1}" y1="{y}" y2="{y + 28}" stroke="{c["fg"]}" stroke-width="2"/>'
    out += t(x0, y + 46, "ingest says OK", 14, anchor="middle")
    out += t(x1, y + 46, "next poll reads it", 14, anchor="middle")
    s, yy = para(y + 72, "No bound today; at best one poll. Alerts never wait for it: checks decide in "
                 "ingest, before the OK.", 14, "mu", width=45, lead=18)
    out += s
    return out, yy + 4


svg("cqrs", int(cqrs_body(THEMES["light"])[1]),
    "The write side, ingest, takes remote write, decides every check and appends one synced record per batch. "
    "The read side, query, reads the same files read-only, pausing 200 ms between polls, into a series cache and "
    "a view of the audit; it serves explain pages and charts today, and the Prometheus query API is planned. "
    "Between them is the log on disk: older segments as .col columns at about 1 byte a sample, the hot tail of "
    "two .seg files at 25. A write is visible to query at the next poll after ingest says OK; nothing bounds that "
    "delay today, and alerts do not wait for it.",
    lambda c: cqrs_body(c)[0])
