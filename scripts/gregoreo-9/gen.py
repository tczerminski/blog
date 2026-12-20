"""Generates the gregoreo part 9 SVGs, light and dark, from trace.json:

    python3 gen.py static/images/gregoreo-9

trace.json is what trace.py printed when it drove gregoreo's real check, store,
deliverer and journal (see trace.py), so every phase, window, LSN and move drawn
here is one the code computed. Only the flags figure is a sketch of a design
gregoreo does not use.

Every figure is 360 units wide and no text is smaller than 13 units: on a
375 px phone the column is about 311 px, so 13 units show as about 11 px.
Animations are CSS only. Each frame is a group shown in its own slot; the last
frame holds, and prefers-reduced-motion shows the last frame alone, as does a
renderer without CSS animations.

    FRAME=k python3 gen.py <dir>   writes every figure with frame k forced, for
                                    checking frames one by one with rsvg-convert.
"""
import json
import os
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
TRACE = json.loads((pathlib.Path(__file__).parent / "trace.json").read_text())
FORCE = os.environ.get("FRAME")
W = 360
FONT = "'DejaVu Sans', 'Bitstream Vera Sans', Verdana, Arial, Helvetica, sans-serif"
MONO = "'DejaVu Sans Mono', Menlo, Consolas, monospace"
THEMES = {
    "": dict(bg="#ffffff", fg="#191919", muted="#595959", faint="#d6d6d6",
             accent="#f47230", strong="#a8440f", lit="#fde3d2",
             good="#2f7d4f", bad="#c0392b", badlit="#f8dcd8", box="#fafafa"),
    "-dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", faint="#4a4a4a",
                  accent="#ffb07f", strong="#ff9a5c", lit="#5a3520",
                  good="#6cc58f", bad="#ff7b6b", badlit="#4f2622", box="#2a2a2a"),
}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def frames_css(n, slot, hold):
    """CSS that shows group .f0 .. .f{n-1} one after another, `slot` seconds
    each, the last for `hold` seconds; reduced motion shows the last only."""
    total = slot * (n - 1) + hold
    out = []
    for i in range(n):
        a, b = 100 * slot * i / total, 100 * slot * (i + 1) / total
        if i == 0:
            kf = f"0%, {b:.2f}% {{ opacity: 1; }} {b + 0.01:.2f}%, 100% {{ opacity: 0; }}"
        elif i == n - 1:
            kf = f"0%, {a:.2f}% {{ opacity: 0; }} {a + 0.01:.2f}%, 100% {{ opacity: 1; }}"
        else:
            kf = (f"0%, {a:.2f}% {{ opacity: 0; }} {a + 0.01:.2f}%, {b:.2f}% {{ opacity: 1; }} "
                  f"{b + 0.01:.2f}%, 100% {{ opacity: 0; }}")
        base = 1 if i == n - 1 else 0
        if FORCE is not None:
            out.append(f".f{i} {{ opacity: {1 if i == int(FORCE) else 0}; }}")
        else:
            out.append(f"@keyframes k{i} {{ {kf} }}\n"
                       f".f{i} {{ opacity: {base}; animation: k{i} {total}s infinite; }}")
    out.append("@media (prefers-reduced-motion: reduce) {\n"
               + "\n".join(f"  .f{i} {{ animation: none; opacity: {1 if i == n - 1 else 0}; }}"
                           for i in range(n)) + "\n}")
    return "\n".join(out)


def doc(h, title, style, body, t):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img">
<title>{esc(title)}</title>
<defs>
<marker id="am" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t['faint']}"/></marker>
<marker id="aa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t['accent']}"/></marker>
<marker id="ab" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t['bad']}"/></marker>
</defs>
<style>
text {{ font-family: {FONT}; fill: {t['fg']}; font-size: 13px; }}
.mono {{ font-family: {MONO}; }}
.muted {{ fill: {t['muted']}; }}
.bold {{ font-weight: bold; }}
.badtext {{ fill: {t['bad']}; }}
.goodtext {{ fill: {t['good']}; }}
.acctext {{ fill: {t['strong']}; }}
.node {{ fill: {t['box']}; stroke: {t['muted']}; stroke-width: 1.2; }}
.nodeon {{ fill: {t['lit']}; stroke: {t['accent']}; stroke-width: 3; }}
.nodebad {{ fill: {t['badlit']}; stroke: {t['bad']}; stroke-width: 2.5; }}
.panel {{ fill: {t['box']}; stroke: {t['faint']}; stroke-width: 1; }}
.edge {{ stroke: {t['faint']}; stroke-width: 1.8; fill: none; marker-end: url(#am); }}
.edgeon {{ stroke: {t['accent']}; stroke-width: 3; fill: none; marker-end: url(#aa); }}
.edgebad {{ stroke: {t['bad']}; stroke-width: 3; fill: none; stroke-dasharray: 6 4; marker-end: url(#ab); }}
.thr {{ stroke: {t['muted']}; stroke-width: 1; stroke-dasharray: 4 3; }}
.dot {{ fill: {t['muted']}; }}
.doton {{ fill: {t['accent']}; stroke: {t['fg']}; stroke-width: 1.2; }}
.rowon {{ fill: {t['lit']}; }}
.rowbad {{ fill: {t['badlit']}; }}
{style}
</style>
<rect width="{W}" height="{h}" fill="{t['bg']}"/>
{body}
</svg>
"""


def write(name, h, title, style, body):
    for suffix, t in THEMES.items():
        (OUT / f"{name}{suffix}.svg").write_text(doc(h, title, style, body(t), t))


def text(x, y, s, cls="", anchor="start"):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    c = f' class="{cls}"' if cls else ""
    return f'<text x="{x}" y="{y}"{a}{c}>{esc(s)}</text>'


def node(x, y, w, h, label, cls="node"):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" class="{cls}"/>'
            + text(x + w / 2, y + h / 2 + 5, label, "bold", "middle"))


def line(x1, y1, x2, y2, cls="edge"):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{cls}"/>'


def path(d, cls="edge"):
    return f'<path d="{d}" class="{cls}"/>'


def group(i, inner):
    return f'<g class="f{i}">{inner}</g>'


# ------------------------------------------------------------- the check
# Four phases on a square, the six edges this run can take between them.
NW, NH = 112, 34
POS = {"OK": (14, 62), "PENDING": (234, 62), "RESOLVING": (14, 170), "FIRING": (234, 170)}
EDGES = {  # (from, to): geometry, the label and where it sits
    ("OK", "PENDING"): ((126, 72, 232, 72), "above", (179, 66)),
    ("PENDING", "OK"): ((234, 88, 128, 88), "below", (179, 106)),
    ("PENDING", "FIRING"): ((290, 96, 290, 168), "held", (298, 137)),
    ("FIRING", "RESOLVING"): ((234, 180, 128, 180), "below", (179, 174)),
    ("RESOLVING", "FIRING"): ((126, 196, 232, 196), "above", (179, 214)),
    ("RESOLVING", "OK"): ((70, 170, 70, 98), "held", (24, 137)),
}


def diagram(lit=None, taken=None, extra=""):
    out = []
    for (a, b), (g, label, (lx, ly)) in EDGES.items():
        out.append(line(*g))
        out.append(text(lx, ly, label, "muted", "middle" if lx not in (24, 298) else "start"))
    for name, (x, y) in POS.items():
        out.append(node(x, y, NW, NH, name))
    if taken in EDGES:
        out.append(line(*EDGES[taken][0], cls="edgeon"))
    if lit:
        x, y = POS[lit]
        out.append(node(x, y, NW, NH, lit, "nodeon"))
    out.append(extra)
    return "".join(out)


def check_figure():
    steps = TRACE["check"]["steps"]
    d = TRACE["check"]["definition"]
    n_samples, window_ms = d["debounce"]["samples"], d["resolve_debounce"]["ms"]
    thr = d["threshold"]
    # 3.2 s a frame: a frame changes up to four lines of monospace (sample,
    # window, guard, facts), and an SVG in an <img> can't be paused.
    style = frames_css(len(steps), 3.2, 6)

    def body(t):
        out = [text(14, 22, f"one series of check {d['name']}, threshold {thr}", "bold"),
               text(14, 42, f"debounce {n_samples} samples, resolve_debounce {window_ms // 1000} s",
                    "muted")]
        out.append('<rect x="8" y="232" width="344" height="94" rx="6" class="panel"/>')
        out.append(text(16, 250, "extended variables and guard", "muted"))
        out.append('<rect x="8" y="334" width="344" height="64" rx="6" class="panel"/>')
        out.append(text(16, 352, "facts in the WAL", "muted"))
        # the samples, as a strip: threshold line and one dot per sample
        # Only the side of the threshold matters to the check, and 0.95 is too
        # close to 0.9 to tell apart at this size, so the strip shows the side.
        x0, dx = 30, 28
        yv = lambda v: 420 if v > thr else 456
        ythr = 438
        out.append(f'<line x1="18" y1="{ythr}" x2="{x0 + dx * 11 + 14}" y2="{ythr}" class="thr"/>')
        out.append(text(14, 484, f"samples 10 s apart, above or below {thr}", "muted"))
        for i, s in enumerate(steps):
            out.append(f'<circle cx="{x0 + dx * i}" cy="{yv(s["value"]):.1f}" r="4" class="dot"/>')
        for i, s in enumerate(steps):
            facts = s["facts"]
            edge = next((f for f in facts if "edge" in f), None)
            taken = (edge["from"], edge["to"]) if edge else None
            inner = [diagram(s["phase"], taken)]
            t_s, v = s["t"] // 1000, s["value"]
            side = ">" if v > thr else "<="
            inner.append(text(16, 270, f"sample t={t_s} s, value {v} ({side} {thr})", "mono"))
            w = s["window"]
            if edge and edge["edge"] in ("FIRED", "RESOLVED"):
                # The guard held on the window that just closed, the one the
                # fact records; the new phase has no window of its own.
                ew = edge["window"]
                inner.append(text(16, 289, f"window: since {ew[0] // 1000} s, count {ew[1]}, held",
                                  "mono acctext"))
            elif w:
                inner.append(text(16, 289, f"window: since {w[0] // 1000} s, count {w[1]}", "mono acctext"))
            else:
                inner.append(text(16, 289, "window: none (nothing to wait for)", "mono muted"))
            # the guard the phase it came from or is in applies
            if edge and edge["edge"] == "FIRED":
                g = f"guard: count {edge['window'][1]} >= {n_samples}, held"
            elif edge and edge["edge"] == "RESOLVED":
                held = s["t"] - edge["window"][0]
                g = f"guard: {held // 1000} s >= {window_ms // 1000} s, held"
            elif s["phase"] == "PENDING":
                g = f"guard: count {w[1]} >= {n_samples}? not yet"
            elif s["phase"] == "RESOLVING":
                g = f"guard: {(s['t'] - w[0]) // 1000} s >= {window_ms // 1000} s? not yet"
            elif edge and edge["edge"].endswith("CANCELLED"):
                g = "guard: none, the other side cancels"
            else:
                g = "guard: none in this phase"
            inner.append(text(16, 308, g, "mono"))
            ys = 372
            if not facts:
                inner.append(text(16, ys, "none: a count going up is no fact" if w else "none",
                                  "mono muted"))
            for f in facts:
                if "edge" in f:
                    inner.append(text(16, ys, f"{f['lsn']:>4} {f['edge']}, cause {s['lsn']}", "mono acctext"))
                else:
                    inner.append(text(16, ys, f"{f['lsn']:>4} alert {f['alert']}, cause {s['lsn']}", "mono bold"))
                ys += 17
            inner.append(f'<circle cx="{x0 + dx * i}" cy="{yv(v):.1f}" r="6" class="doton"/>')
            out.append(group(i, "".join(inner)))
        return "\n".join(out)

    write("series-machine", 496,
          "gregoreo's check machine, drawn with the six edges a check with two debounces and no "
          "max_gap can take, driven by twelve real samples: OK, PENDING with a count "
          "of 1 and 2, cancelled by a dip, PENDING again to a count of 3, which fires; "
          "RESOLVING, cancelled by a sample above, RESOLVING again until 20 s of data time "
          "have passed, which resolves. Each edge is a fact in the WAL citing its sample.",
          style, body)


# ------------------------------------------------------------ the refusal
def wrap(s, width=24):
    """`s` in lines of at most `width` characters, broken at spaces."""
    lines = [""]
    for word in s.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append(word)
        else:
            lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def refusal_figure():
    q = TRACE["quarantine"]
    msg = TRACE["refusals"][1].split(": ", 1)[1]
    ident = q["event"].split("identity='")[1].split("'")[0]
    style = frames_css(4, 3.2, 6)
    illegal = (100, 98, 100, 168)

    def body(t):
        out = [text(14, 22, "check skips: its _step has a bug", "bold"),
               text(14, 42, f"sample at LSN {q['failed_lsn']}: value {q['value']}, above {q['threshold']}",
                    "muted")]
        out.append('<rect x="8" y="232" width="344" height="134" rx="6" class="panel"/>')
        frames = [
            (diagram("OK"), ["the series is OK", "the sample arrives"]),
            (diagram("OK", extra=line(*illegal, cls="edgebad")),
             ["_step returns RESOLVING", "evaluate asks the table for", "(OK, RESOLVING, SAMPLE)"]),
            (diagram("OK", extra=line(*illegal, cls="edgebad")),
             ["no row: IllegalTransition"] + wrap(msg)),
            # The last frame is what reduced motion shows: the series still
            # in OK (no phase change was recorded) and the refused move drawn.
            (diagram("OK", extra=line(*illegal, cls="edgebad")),
             [f"LSN {q['fact_lsn']}: CheckQuarantined", ident, f"failed_lsn {q['failed_lsn']}",
              "error IllegalTransition", "no phase change recorded"]),
        ]
        for i, (dia, rows) in enumerate(frames):
            inner = [dia]
            for j, r in enumerate(rows):
                cls = "mono badtext" if i == 2 and j > 0 else "mono"
                if i == 3 and j == 0:
                    cls = "mono bold"
                inner.append(text(16, 254 + 21 * j, r, cls))
            out.append(group(i, "".join(inner)))
        return "\n".join(out)

    assert msg in q["event"]
    write("refused", 376,
          "A check whose step proposes OK to RESOLVING, a move the transition table has no row "
          "for: evaluate raises IllegalTransition, nothing is recorded for the series, and the "
          f"store writes CheckQuarantined at LSN {q['fact_lsn']} naming the failing sample at "
          f"LSN {q['failed_lsn']}.",
          style, body)


# ------------------------------------------------------------- delivery
DPOS = {"RESUMING": (14, 56), "FOLLOWING": (234, 56), "STOPPED": (14, 140), "FAILED": (234, 140)}
DEDGES = {
    ("RESUMING", "POLLED"): ((126, 73, 232, 73), (179, 67)),
    ("FOLLOWING", "POLLED"): ("M 270 56 C 262 30, 318 30, 310 56", (290, 30)),
    ("RESUMING", "STOP_ASKED"): ((60, 90, 60, 138), (66, 118)),
    ("FOLLOWING", "STOP_ASKED"): ((250, 90, 120, 139), None),
    ("RESUMING", "FAILED"): ((110, 90, 240, 139), None),
    ("FOLLOWING", "FAILED"): ((300, 90, 300, 138), (306, 118)),
}
JPOS = {"TORN": (14, 234), "COMPLETE": (234, 234), "EMPTY": (14, 314), "UNSYNCED": (234, 314)}
JEDGES = {
    ("TORN", "SEALED"): ((126, 251, 232, 251), (179, 245)),
    ("EMPTY", "APPENDED"): ((126, 331, 232, 331), (179, 325)),
    ("COMPLETE", "APPENDED"): ((258, 268, 258, 312), (252, 295)),
    ("UNSYNCED", "SYNCED"): ((334, 314, 334, 270), (270, 295)),
}


def machine(pos, edges, lit, taken, bad=None):
    out = []
    for (a, ev), (g, lab) in edges.items():
        out.append(path(g) if isinstance(g, str) else line(*g))
        if lab:
            anchor = "end" if lab[0] == 252 else ("start" if lab[0] in (66, 270, 306) else "middle")
            out.append(text(lab[0], lab[1], ev, "muted", anchor))
    for name, (x, y) in pos.items():
        out.append(node(x, y, NW, NH, name))
    if taken in edges:
        g = edges[taken][0]
        out.append(path(g, "edgeon") if isinstance(g, str) else line(*g, cls="edgeon"))
    if lit:
        x, y = pos[lit]
        out.append(node(x, y, NW, NH, lit, "nodebad" if bad else "nodeon"))
    return "".join(out)


def deliver_figure():
    moves = TRACE["deliver"]["moves"]
    calls = ["Journal(path), torn tail"] + ["poll() #1"] * 3 + ["poll() #2"] + ["poll() #3"] * 3 \
        + ["stop()", "poll() after stop()"]
    assert len(calls) == len(moves)
    # The constructor takes no edge, so `step` never records it; it gets a
    # frame of its own, from the trace's steps, to show the initial state.
    built = TRACE["deliver"]["steps"][1]
    assert built["call"] == "Deliverer(source, journal)"
    frames = [moves[0], None] + moves[1:]
    calls = [calls[0], built["call"]] + calls[1:]
    style = frames_css(len(frames), 3.2, 6)
    refused = TRACE["deliver"]["steps"][-1]["refused"]

    def body(t):
        out = [text(14, 22, "Deliverer.State", "bold"),
               text(14, 202, "Journal.Tail", "bold")]
        out.append('<rect x="8" y="364" width="344" height="76" rx="6" class="panel"/>')
        d_state, j_state = None, None
        for i, move in enumerate(frames):
            if move is None:
                d_state = built["deliverer"]
                inner = [machine(DPOS, DEDGES, d_state, None), machine(JPOS, JEDGES, j_state, None),
                         text(16, 384, f"call: {calls[i]}", "mono"),
                         text(16, 405, "Deliverer.State:", "mono muted"),
                         text(16, 424, f"starts in {d_state}", "mono acctext")]
                out.append(group(i, "".join(inner)))
                continue
            machine_name, before, event, after = move
            d_taken = j_taken = None
            bad = after == "refused"
            if machine_name == "Deliverer.State":
                d_taken = (before, event)
                d_state = before if bad else after
            else:
                j_taken = (before, event)
                j_state = after
            inner = [machine(DPOS, DEDGES, d_state, d_taken, bad),
                     machine(JPOS, JEDGES, j_state, j_taken)]
            if d_state is None:
                inner.append(text(180, 44, "no Deliverer yet", "muted", "middle"))
            inner.append(text(16, 384, f"call: {calls[i]}", "mono"))
            if bad:
                inner.append(text(16, 405, "IllegalTransition: no transition", "mono badtext"))
                inner.append(text(16, 424, "from State.STOPPED on Event.POLLED", "mono badtext"))
            else:
                inner.append(text(16, 405, f"{machine_name}:", "mono muted"))
                inner.append(text(16, 424, f"{before} --{event}--> {after}", "mono acctext"))
            out.append(group(i, "".join(inner)))
        return "\n".join(out)

    assert refused == "IllegalTransition: no transition from State.STOPPED on Event.POLLED"
    write("deliver", 450,
          "deliver's two machines stepped by real calls over a scripted audit, in the order step "
          "was called: the journal's torn tail is sealed at open; the deliverer starts in "
          "RESUMING, the first poll moves it to FOLLOWING and later ones keep it there; each "
          "notification "
          "takes the journal's tail COMPLETE to UNSYNCED and back once synced; stop() moves "
          "the deliverer to STOPPED, and a poll after it is refused with IllegalTransition.",
          style, body)


# ---------------------------------------------------------------- flags
FLAG_ROWS = [  # firing, pending_since, resolving_since -> the SeriesState variant, or None
    ("False", "None", "None", "OK"),
    ("False", "t", "None", "Pending"),
    ("False", "None", "t", None),
    ("False", "t", "t", None),
    ("True", "None", "None", "Firing"),
    ("True", "t", "None", None),
    ("True", "None", "t", "Resolving"),
    ("True", "t", "t", None),
]
WHY = {2: "resolving, never fired", 3: "waits both ways", 5: "pending yet firing",
       7: "all at once"}


def flags_figure():
    n = len(FLAG_ROWS) + 1
    style = frames_css(n, 1.6, 6)
    cols = (14, 74, 146, 226)
    y0, dy = 92, 26

    def body(t):
        out = [text(14, 22, "a sketch: a series as three fields", "bold"),
               text(14, 42, "firing: bool, pending_since: int | None,", "mono muted"),
               text(14, 60, "resolving_since: int | None", "mono muted")]
        for x, h in zip(cols, ("firing", "pending", "resolving", "SeriesState")):
            out.append(text(x, y0 - 8, h, "bold"))
        rows = []
        for r, (f, p, rs, v) in enumerate(FLAG_ROWS):
            y = y0 + r * dy
            rows.append(f'<rect x="8" y="{y}" width="344" height="{dy - 2}" rx="4" class="RC{r}"/>')
            for x, s in zip(cols[:3], (f, p, rs)):
                rows.append(text(x, y + 17, s, "mono"))
            rows.append(text(cols[3], y + 17, v if v else "none", "mono" if v else "mono badtext"))
        base = "".join(rows).replace('class="RC', 'fill="none" class="RC')
        out.append(base)
        for i in range(n):
            inner = []
            lit = range(len(FLAG_ROWS)) if i == n - 1 else [i]
            for r in lit:
                if i == n - 1 and FLAG_ROWS[r][3]:
                    continue
                cls = "rowbad" if FLAG_ROWS[r][3] is None else "rowon"
                y = y0 + r * dy
                inner.append(f'<rect x="8" y="{y}" width="344" height="{dy - 2}" rx="4" class="{cls}"/>')
                f, p, rs, v = FLAG_ROWS[r]
                for x, s in zip(cols[:3], (f, p, rs)):
                    inner.append(text(x, y + 17, s, "mono"))
                inner.append(text(cols[3], y + 17, v if v else "none", "mono bold" if v else "mono badtext"))
            yc = y0 + len(FLAG_ROWS) * dy + 24
            if i == n - 1:
                inner.append(text(14, yc, "4 of 8 combinations have no variant:", "bold"))
                inner.append(text(14, yc + 19, "the fields can hold them, the machine can't", "muted"))
            elif FLAG_ROWS[i][3]:
                inner.append(text(14, yc, f"SeriesState.{FLAG_ROWS[i][3]}", "mono bold"))
            else:
                inner.append(text(14, yc, f"no variant: {WHY[i]}", "badtext bold"))
            out.append(group(i, "".join(inner)))
        return "\n".join(out)

    write("flags", y0 + len(FLAG_ROWS) * dy + 56,
          "A sketch of a design gregoreo does not use: three fields, firing, pending_since and "
          "resolving_since, have 8 combinations; "
          "gregoreo's SeriesState has a variant for 4 of them (OK, Pending, Firing, Resolving). "
          "The other 4, such as resolving without ever firing, are values the fields can hold "
          "and the machine cannot.",
          style, body)


check_figure()
refusal_figure()
deliver_figure()
flags_figure()
