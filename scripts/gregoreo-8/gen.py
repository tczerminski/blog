"""Generates the gregoreo part 8 SVGs, light and dark: python3 gen.py static/images/gregoreo-8

Every figure is 360 units wide and no text is smaller than 13 units. The blog's
column is about 311 px wide on a 375 px phone, so 13 units show as about 11 px.
The numbers and their sources are in the HTML comment at the top of
content/posts/gregoreo-guardrails.md. The growth chart reads growth.json,
which measure.sh writes.
"""
import json, math, pathlib, sys

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
W = 360
FONT = "'DejaVu Sans', 'Bitstream Vera Sans', Verdana, Arial, Helvetica, sans-serif"
MONO = "'DejaVu Sans Mono', Menlo, Consolas, monospace"
THEMES = {
    "": dict(bg="#ffffff", fg="#191919", muted="#595959", faint="#e0e0e0",
             accent="#f47230", strong="#a8440f", soft="#f9a26c",
             good="#2f7d4f", bad="#c0392b", box="#fafafa"),
    "-dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", faint="#3a3a3a",
                  accent="#ffb07f", strong="#ff9a5c", soft="#b4561f",
                  good="#6cc58f", bad="#ff7b6b", box="#2a2a2a"),
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def doc(h, title, style, body, t):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img">
<title>{esc(title)}</title>
<style>
text {{ font-family: {FONT}; fill: {t['fg']}; font-size: 13px; }}
.mono {{ font-family: {MONO}; }}
.muted {{ fill: {t['muted']}; }}
.box {{ fill: {t['box']}; stroke: {t['muted']}; stroke-width: 1.2; }}
.grid {{ stroke: {t['faint']}; stroke-width: 1; }}
{style}
</style>
<rect width="{W}" height="{h}" fill="{t['bg']}"/>
{body}
</svg>
"""


def write(name, title, style_fn, body_fn):
    for suffix, t in THEMES.items():
        body, h = body_fn(t)
        (OUT / f"{name}{suffix}.svg").write_text(doc(h, title, style_fn(t), body, t))


def lines(x, y, rows, cls="muted", step=18):
    return "\n".join(f'<text x="{x}" y="{y + i * step}" class="{cls}">{esc(r)}</text>'
                     for i, r in enumerate(rows))


# ---------------------------------------------------------------- backlog
# What each check found in the tree when it was added, or when it was first
# measured, for the ones not built yet. Log scale: the counts span 12 to 8,380,
# and the units differ by row, so each row is a dot, not a bar to compare.
BACKLOG = [
    ("Merged on master, 20 December", "dot", [
        ("strict mypy over tests/ and bench/", 8380, "errors"),
        ("strict mypy over gregoreo/", 712, "errors"),
        ("closure rule", 169, "helpers to fold"),
        ("no assert in gregoreo/", 77, "asserts"),
        ("census of ignores and casts", 54, "escape hatches"),
        ("pytest warnings are errors", 46, "failing tests"),
        ("process import rules (ADR 0065)", 12, "imports across processes"),
    ]),
    ("Built, on a branch not merged yet", "dot-soft", [
        ("pip-audit over 44 locked packages", 0, "known vulnerabilities"),
    ]),
    ("Planned, not built", "dot-open", [
        ("ruff families over tests/ and bench/", 1305, "findings"),
        ("private accesses in tests and bench", 926, "accesses"),
        ("ruff families over gregoreo/", 96, "findings"),
        ("vulture over gregoreo/", 48, "unused names"),
    ]),
]
BX0, BX1 = 14, 290
DECADES = 4  # 1 to 10,000


def bx(v):
    return BX0 + (BX1 - BX0) * math.log10(v) / DECADES


def backlog_style(t):
    return f""".dot {{ fill: {t['accent']}; }}
.dot-soft {{ fill: {t['soft']}; }}
.dot-open {{ fill: {t['bg']}; stroke: {t['accent']}; stroke-width: 2.5; }}
.stem {{ stroke: {t['faint']}; stroke-width: 2; }}
.zero {{ stroke: {t['good']}; stroke-width: 3; }}"""


def backlog_body(t):
    o = [f'<text x="{W/2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">What each check found</text>',
         f'<text x="{W/2}" y="46" text-anchor="middle" font-size="15" font-weight="bold">when it was added or first measured</text>',
         f'<text x="{W/2}" y="66" text-anchor="middle" class="muted">gregoreo, 12 days old: 30,414 lines of code</text>']
    y = 84
    rows, top = [], y
    for g, (head, kind, items) in enumerate(BACKLOG):
        y += 18 if g else 6
        o.append(f'<text x="{BX0}" y="{y+8}" font-size="14" font-weight="bold">{esc(head)}</text>')
        y += 26
        for label, v, unit in items:
            o.append(f'<text x="{BX0}" y="{y+10}">{esc(label)}</text>')
            rows.append((y + 22, v, unit, kind))
            y += 44
    bottom = y - 8
    grid = []
    for d in range(DECADES + 1):
        gx = bx(10 ** d)
        grid.append(f'<line class="grid" x1="{gx:.1f}" y1="{top}" x2="{gx:.1f}" y2="{bottom}"/>'
                    f'<text x="{gx:.1f}" y="{bottom+18}" text-anchor="middle" class="muted">{10 ** d:,}</text>')
    o = o[:3] + grid + o[3:]
    for cy, v, unit, kind in rows:
        label = f"{v:,} {unit}"
        if v == 0:
            o.append(f'<line class="zero" x1="{BX0}" y1="{cy - 6}" x2="{BX0}" y2="{cy + 6}"/>')
            o.append(f'<text x="{BX0 + 8}" y="{cy + 5}" class="muted">{esc(label)}</text>')
            continue
        cx = bx(v)
        o.append(f'<circle class="{kind}" cx="{cx:.1f}" cy="{cy}" r="5.5"/>')
        # The label goes right of the dot, or left of it where it would run past the edge.
        if cx + 10 + 7.6 * len(label) > W - 6:
            o.append(f'<text x="{cx - 10:.1f}" y="{cy + 5}" text-anchor="end" class="muted">{esc(label)}</text>')
        else:
            o.append(f'<text x="{cx + 10:.1f}" y="{cy + 5}" class="muted">{esc(label)}</text>')
    o.append(lines(BX0, bottom + 44, ["Log scale; each row has its own unit.",
                                      "12 imports: counted by hand for the ADR."]))
    return "\n".join(o), bottom + 72


write("backlog",
      "What each check found in gregoreo when it was added or first measured, log scale. Merged on master on 20 December: strict mypy 8,380 errors in tests and bench and 712 in gregoreo, the closure rule 169 helpers, 77 asserts, 54 ignores and casts, 46 tests failing on warnings, 12 imports across processes counted by hand for ADR 0065. Built on a branch not merged yet: pip-audit, 0 known vulnerabilities in 44 packages. Planned, not built: ruff families 1,305 findings in tests and bench and 96 in gregoreo, 926 private accesses in tests and bench, vulture 48 unused names",
      backlog_style, backlog_body)


# ---------------------------------------------------------------- growth
# master's state at the end of each day, 7 to 19 December, as measure.sh
# counted it in gregoreo's dev container (mypy 2.5.0, ruff 0.17.6). A day with
# no merge repeats the day before.
ROWS = json.loads((pathlib.Path(__file__).parent / "growth.json").read_text())
STATE = {int(r["label"]): r for r in ROWS if r["kind"] == "day"}
DAYS = sorted(STATE)
for r in STATE.values():
    r["rate"] = 1000 * r["mypy"] / r["lines"]
PANELS = [  # (title, key, how the end labels are written)
    ("lines of Python in gregoreo/", "lines", "{:,}"),
    ("strict mypy errors in gregoreo/", "mypy", "{:,}"),
    ("mypy errors per 1,000 lines", "rate", "{:.1f}"),
    ("private accesses in tests and bench", "slf001", "{:,}"),
    ("asserts in gregoreo/", "s101", "{:,}"),
]
GX0, GX1, PH, PGAP = 20, 290, 62, 48


def gx(day):
    return GX0 + (GX1 - GX0) * (day - DAYS[0]) / (DAYS[-1] - DAYS[0])


def growth_style(t):
    return f""".line {{ fill: none; stroke: {t['accent']}; stroke-width: 2.5; stroke-linejoin: round; }}
.dot {{ fill: {t['accent']}; }}"""


def growth_body(t):
    o = [f'<text x="{W/2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">The backlog grows with the code</text>',
         f'<text x="{W/2}" y="46" text-anchor="middle" class="muted">master at the end of each day, December</text>']
    y = 70
    for title, k, fmt in PANELS:
        top = y + 22
        base = top + PH
        vmax = max(STATE[d][k] for d in DAYS)
        o.append(f'<text x="{GX0 - 6}" y="{y+12}" font-weight="bold">{esc(title)}</text>')
        o.append(f'<line class="grid" x1="{GX0}" y1="{base}" x2="{GX1}" y2="{base}"/>')
        pts = [(gx(d), base - PH * STATE[d][k] / vmax) for d in DAYS]
        o.append('<path class="line" d="M' + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts) + '"/>')
        first, last = STATE[DAYS[0]][k], STATE[DAYS[-1]][k]
        o.append(f'<circle class="dot" cx="{pts[0][0]:.1f}" cy="{pts[0][1]:.1f}" r="3.5"/>'
                 f'<circle class="dot" cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="3.5"/>')
        if k == "rate":
            # The rate's shape is the point: label its low and its high too.
            low = min(DAYS, key=lambda d: STATE[d][k])
            px, py = pts[DAYS.index(low)]
            o.append(f'<text x="{px:.1f}" y="{py + 16:.1f}" text-anchor="middle" class="muted">{fmt.format(STATE[low][k])}</text>')
            o.append(f'<text x="{pts[0][0] + 4:.1f}" y="{pts[0][1] + 20:.1f}" class="muted">{fmt.format(first)}</text>')
        else:
            o.append(f'<text x="{pts[0][0] + 8:.1f}" y="{base - 6}" class="muted">{fmt.format(first)}</text>')
        o.append(f'<text x="{pts[-1][0] + 8:.1f}" y="{pts[-1][1] + 5:.1f}">{fmt.format(last)}</text>')
        y = base + PGAP - 22
    bottom = y + 22 - PGAP + 4
    for d in (7, 10, 13, 16, 19):
        o.append(f'<text x="{gx(d):.1f}" y="{bottom + 18}" text-anchor="middle" class="muted">{d}</text>')
    o.append(lines(GX0 - 6, bottom + 46, ["Each panel has its own scale. The checks",
                                         "became gates on master on 20 December."]))
    return "\n".join(o), bottom + 74


def growth_title():
    a, b = STATE[DAYS[0]], STATE[DAYS[-1]]
    rates = [STATE[d]["rate"] for d in DAYS]
    return (f"master at the end of each day from 7 to 19 December, measured in the gates' Linux container: "
            f"lines of Python in gregoreo grew from {a['lines']:,} to {b['lines']:,}, strict mypy errors from "
            f"{a['mypy']} to {b['mypy']}, errors per 1,000 lines between {min(rates):.1f} and {max(rates):.1f}, "
            f"about 6 from 11 to 16 December and more than double that from the 17th, private accesses in tests and "
            f"benchmarks from {a['slf001']:,} to {b['slf001']:,}, asserts in gregoreo from {a['s101']} to {b['s101']}")


write("growth", growth_title(), growth_style, growth_body)


# ---------------------------------------------------------------- refusal
# tests/test_architecture.py on a copy of the tree with one line added to
# gregoreo/ingest/application/store.py. Four stages about 2.6 s apart; each
# stage's elements fade in and stay, and the last frame, which shows
# everything, holds for 13 s so the output can be read. Reduced motion shows
# that frame.
REF_T = 22
BOXES = [  # (x, y, width, package, layers as (dx, dy, width)); facts' layers side by side
    (14, 130, 130, "ingest/", [("domain", 5, 30, 120), ("application", 5, 60, 120), ("infrastructure", 5, 90, 120)]),
    (206, 130, 130, "query/", [("__init__", 5, 30, 120), ("domain", 5, 60, 120), ("infrastructure", 5, 90, 120)]),
    (14, 286, 332, "facts/", [("domain", 5, 30, 150), ("infrastructure (.col)", 177, 30, 150)]),
]
LH = 25


def kf(name, show_at):
    """Opacity 0 until show_at%, then 1 to the end of the loop."""
    return (f"@keyframes {name} {{ 0%, {show_at - 0.01:.2f}% {{ opacity: 0; }} {show_at + 2:.2f}%, 100% {{ opacity: 1; }} }}"
            f"\n.{name} {{ animation: {name} {REF_T}s infinite; }}")


def refusal_style(t):
    names = {"r1": 4, "r2": 16, "r3": 28, "r4": 40}
    s = [f""".code {{ font-family: {MONO}; }}
.add {{ fill: {t['good']}; }}
.layer {{ fill: {t['bg']}; stroke: {t['muted']}; stroke-width: 1; }}
.hot {{ fill: none; stroke: {t['bad']}; stroke-width: 2.5; }}
.bad {{ fill: {t['bad']}; }}
.edge {{ fill: none; stroke: {t['bad']}; stroke-width: 2.5; marker-end: url(#ab); }}
.path12 {{ fill: none; stroke: {t['bad']}; stroke-width: 2; stroke-dasharray: 5 4; marker-end: url(#ab); }}
.out {{ fill: {t['box']}; stroke: {t['bad']}; stroke-width: 1.5; }}"""]
    s += [kf(n, at) for n, at in names.items()]
    s.append("@media (prefers-reduced-motion: reduce) { " + ", ".join("." + n for n in names)
             + " { animation: none; opacity: 1; } }")
    return "\n".join(s)


def refusal_body(t):
    o = [f'<defs><marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" '
         f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{t["bad"]}"/></marker></defs>',
         f'<text x="{W/2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">One import, three rules</text>']
    # The change.
    o.append(f'<rect class="box" x="14" y="40" width="332" height="58" rx="6"/>')
    o.append(f'<text x="24" y="62" class="muted code">ingest/application/store.py</text>')
    o.append(f'<text x="24" y="85" class="code add r1">+import gregoreo.query.domain.episodes</text>')
    # The layout: a box per package, a box per layer.
    where = {}
    for x, y, w, pkg, layers in BOXES:
        h = max(dy for _, _, dy, _ in layers) + LH + 6
        o.append(f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>')
        o.append(f'<text x="{x + 8}" y="{y + 20}" font-weight="bold">{pkg}</text>')
        for layer, dx, dy, lw in layers:
            o.append(f'<rect class="layer" x="{x + dx}" y="{y + dy}" width="{lw}" height="{LH}" rx="4"/>')
            o.append(f'<text x="{x + dx + 7}" y="{y + dy + 17}">{esc(layer)}</text>')
            where[(pkg, layer)] = (x + dx, y + dy, lw, LH)

    def ring(key, cls):
        x, y, w, h = where[key]
        return f'<rect class="hot {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/>'

    # Stage 2: the import itself, rules 3 and 5.
    ax, ay, aw, ah = where[("ingest/", "application")]
    bx_, by_, _, bh = where[("query/", "domain")]
    o.append(ring(("ingest/", "application"), "r2") + ring(("query/", "domain"), "r2"))
    o.append(f'<path class="edge r2" d="M{ax + aw} {ay + ah / 2} L{bx_ - 2} {by_ + bh / 2}"/>')
    o.append(f'<text x="{(ax + aw + bx_) / 2}" y="{ay - 8}" text-anchor="middle" class="bad r2" font-weight="bold">rules</text>')
    o.append(f'<text x="{(ax + aw + bx_) / 2}" y="{ay + ah + 18}" text-anchor="middle" class="bad r2" font-weight="bold">3 and 5</text>')
    # Stage 3: what Python runs on that import: query's package __init__, which
    # wires its infrastructure, which reads .col: rule 12, for 17 modules of ingest.
    ix, iy, iw, ih = where[("query/", "__init__")]
    qx, qy, qw, qh = where[("query/", "infrastructure")]
    fx, fy, fw, fh = where[("facts/", "infrastructure (.col)")]
    o.append(ring(("query/", "__init__"), "r3") + ring(("query/", "infrastructure"), "r3")
             + ring(("facts/", "infrastructure (.col)"), "r3"))
    o.append(f'<path class="path12 r3" d="M{ix + iw + 3} {iy + ih / 2} L{ix + iw + 6} {iy + ih / 2} '
             f'L{ix + iw + 6} {qy + qh / 2} L{qx + qw + 3} {qy + qh / 2}"/>')
    o.append(f'<path class="path12 r3" d="M{qx + 40} {qy + qh} L{qx + 40} {fy - 2}"/>')
    o.append(f'<text x="{qx + 48}" y="{qy + qh + 22}" class="bad r3" font-weight="bold">rule 12</text>')
    dbot = 286 + 30 + LH + 6
    # Stage 4: the test's answer. Only text the run printed, wrapped; "..."
    # marks a cut inside a line. The rule 5 and rule 12 lines start, as the
    # rule 3 line does, with "gregoreo.ingest.application.store:".
    oy = dbot + 34
    out = [
        ("bold", "FAILED tests/test_architecture.py::"),
        ("bold", "test_the_package_keeps_every_rule"),
        ("", "gregoreo.ingest.application.store:"),
        ("", "imports 'gregoreo.query.domain.episodes'"),
        ("", "(rule 3: a package imports only facts"),
        ("", "and itself (verify also ingest and"),
        ("", "compact))"),
        ("", "... imports 'gregoreo.query.domain."),
        ("", "episodes' (rule 5: an application"),
        ("", "imports only the domains and its own"),
        ("", "application)"),
        ("", "... reaches 'gregoreo.facts."),
        ("", "infrastructure.compacted' through ..."),
        ("", "-> gregoreo.query -> gregoreo.query."),
        ("", "infrastructure.series_follower -> ..."),
        ("", "(rule 12: ingest does not know the"),
        ("", ".col format)"),
    ]
    oh = 24 + 18 * len(out)
    o.append(f'<g class="r4"><rect class="out" x="14" y="{oy}" width="332" height="{oh}" rx="6"/>')
    for i, (w, text) in enumerate(out):
        weight = ' font-weight="bold" class="code bad"' if w else ' class="code"'
        o.append(f'<text x="22" y="{oy + 22 + 18 * i}"{weight} font-size="13">{esc(text)}</text>')
    o.append('</g>')
    o.append(f'<text x="{W/2}" y="{oy + oh + 24}" text-anchor="middle" class="muted r4">and a rule 12 line for each of 16 more</text>')
    o.append(f'<text x="{W/2}" y="{oy + oh + 44}" text-anchor="middle" class="muted r4">modules of ingest: 19 violations</text>')
    return "\n".join(o), oy + oh + 60


write("arch-refusal",
      "An architecture test refusing one import. A line added to gregoreo/ingest/application/store.py, import gregoreo.query.domain.episodes, breaks rule 3 (a package imports only facts and itself) and rule 5 (an application imports only the domains and its own application); through query's package init, which wires its infrastructure, 17 modules of ingest also reach the .col format, rule 12. tests/test_architecture.py fails with 19 violations",
      refusal_style, refusal_body)
print("ok")
