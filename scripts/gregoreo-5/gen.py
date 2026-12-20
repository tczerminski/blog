"""Generates the gregoreo part 5 SVGs, light and dark: python3 gen.py static/images/gregoreo-5

Every figure is 360 units wide and no text is smaller than 13 units. The blog's
column is about 311 px wide on a 375 px phone, so 13 units show as about 11 px.
"""
import pathlib, sys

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
{style}
</style>
<rect width="{W}" height="{h}" fill="{t['bg']}"/>
{body}
</svg>
"""


def write(name, h, title, style_fn, body_fn):
    for suffix, t in THEMES.items():
        (OUT / f"{name}{suffix}.svg").write_text(doc(h, title, style_fn(t), body_fn(t), t))


def lines(x, y, rows, cls="muted", step=18):
    return "\n".join(f'<text x="{x}" y="{y + i * step}" class="{cls}">{esc(r)}</text>'
                     for i, r in enumerate(rows))


# ---------------------------------------------------------------- cycle
# Four steps of 3 s. Every text stays at full opacity; only an outline and the
# arrow into the step light up, so no frame has unreadable text. The last step
# holds to 100%, and reduced motion shows that frame.
CYCLE_T = 12
BOX_X, BOX_W, BOX_H = 14, 306, 104
BOX_Y = [46, 172, 298, 424]


def cycle_style(t):
    frames = [
        "0%, 25% { opacity: 1; } 27%, 100% { opacity: 0; }",
        "0%, 25% { opacity: 0; } 27%, 50% { opacity: 1; } 52%, 100% { opacity: 0; }",
        "0%, 50% { opacity: 0; } 52%, 75% { opacity: 1; } 77%, 100% { opacity: 0; }",
        "0%, 75% { opacity: 0; } 77%, 100% { opacity: 1; }",
    ]
    s = [f"@keyframes on{i} {{ {f} }}\n.s{i} {{ animation: on{i} {CYCLE_T}s infinite; }}"
         for i, f in enumerate(frames)]
    s.append(f""".hi {{ fill: none; stroke: {t['accent']}; stroke-width: 3; }}
.pill-red {{ fill: {t['bad']}; }} .pill-green {{ fill: {t['good']}; }} .pill-acc {{ fill: {t['strong']}; }}
.arrow {{ stroke: {t['muted']}; stroke-width: 1.6; fill: none; marker-end: url(#am); }}
.arrow-on {{ stroke: {t['accent']}; stroke-width: 2.6; fill: none; marker-end: url(#aa); }}
@media (prefers-reduced-motion: reduce) {{
  .s0, .s1, .s2 {{ animation: none; opacity: 0; }}
  .s3 {{ animation: none; opacity: 1; }}
}}""")
    return "\n".join(s)


def cycle_body(t):
    boxes = [
        ("1. Test author", ["writes tests from the requirements", "and commits them first, failing", "for the right reason"], "pill-red", "RED"),
        ("2. Implementer", ["a second agent makes them pass;", "the diff of tests/ must stay", "empty"], "pill-green", "GREEN"),
        ("3. Mutation pass", ["the test author mutates that", "diff; each survivor is pinned by", "a test or proven equivalent"], "pill-acc", "PINNED"),
        ("4. Review", ["a reviewer on another model", "probes and mutates the round's", "fresh code"], "pill-acc", "PROBED"),
    ]

    def marker(mid, color):
        return (f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" '
                f'markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>')

    out = [f'<defs>{marker("am", t["muted"])}{marker("aa", t["accent"])}</defs>',
           f'<text x="{W/2}" y="28" text-anchor="middle" font-size="16" font-weight="bold">Two authors, one round</text>']
    for i, (head, rows, pill, tag) in enumerate(boxes):
        y = BOX_Y[i]
        out.append(f'<rect class="box" x="{BOX_X}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="9"/>')
        out.append(f'<rect class="hi s{i}" x="{BOX_X}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="9"/>')
        out.append(f'<text x="{BOX_X+14}" y="{y+26}" font-size="14" font-weight="bold">{esc(head)}</text>')
        out.append(f'<rect x="{BOX_X+BOX_W-84}" y="{y+10}" width="72" height="22" rx="11" class="{pill}"/>'
                   f'<text x="{BOX_X+BOX_W-48}" y="{y+26}" font-weight="bold" text-anchor="middle" style="fill:{t["bg"]}">{tag}</text>')
        out.append(lines(BOX_X + 14, y + 50, rows))
    cx = BOX_X + BOX_W / 2
    for i in (1, 2, 3):
        d = f"M{cx} {BOX_Y[i-1]+BOX_H+2} L{cx} {BOX_Y[i]-3}"
        out.append(f'<path class="arrow" d="{d}"/><path class="arrow-on s{i}" d="{d}"/>')
    rx = BOX_X + BOX_W + 18
    loop = (f"M{BOX_X+BOX_W+2} {BOX_Y[3]+BOX_H/2} L{rx} {BOX_Y[3]+BOX_H/2} "
            f"L{rx} {BOX_Y[0]+BOX_H/2} L{BOX_X+BOX_W+5} {BOX_Y[0]+BOX_H/2}")
    out.append(f'<path class="arrow" d="{loop}"/><path class="arrow-on s0" d="{loop}"/>')
    my = (BOX_Y[0] + BOX_Y[3] + BOX_H) / 2
    out.append(f'<text x="{rx+14}" y="{my}" text-anchor="middle" class="muted" '
               f'transform="rotate(-90 {rx+14} {my})">next change</text>')
    out.append(lines(BOX_X, BOX_Y[3] + BOX_H + 28,
                     ["Steps 1 and 3 are one agent, step 2 another:", "whoever writes the code never writes its tests."]))
    return "\n".join(out)


write("two-agent-cycle", 578,
      "The two-agent round: the test author commits failing tests, a second agent makes them pass without touching tests/, the test author mutates that diff and pins or proves every survivor, and a reviewer on another model probes the round's fresh code",
      cycle_style, cycle_body)

# ---------------------------------------------------------------- mutant
MUT_T = 14
LANE_X, LANE_W, LANE_H = 14, 332, 292


def kf(name, show_at):
    """Opacity 0 until show_at%, then 1 to the end of the loop (the final frame shows all)."""
    return (f"@keyframes {name} {{ 0%, {show_at-0.01:.2f}% {{ opacity: 0; }} {show_at+1.5:.2f}%, 100% {{ opacity: 1; }} }}"
            f"\n.{name} {{ animation: {name} {MUT_T}s infinite; }}")


def mutant_style(t):
    names = ["m1"] + [f"t{i}" for i in range(6)] + ["v"]
    s = [f""".code {{ font-family: {MONO}; font-size: 14px; }}
.strike {{ stroke: {t['bad']}; stroke-width: 2; }}
.mut {{ fill: {t['strong']}; font-weight: bold; }}
.pass {{ fill: {t['good']}; }} .fail {{ fill: {t['bad']}; }} .pend {{ fill: {t['faint']}; }}
.stamp-k {{ fill: none; stroke: {t['bad']}; stroke-width: 2.5; }}
.stamp-s {{ fill: none; stroke: {t['strong']}; stroke-width: 2.5; }}""",
         kf("m1", 12)]
    s += [kf(f"t{i}", 25 + i * 6) for i in range(6)]
    s.append(kf("v", 64))
    s.append("@media (prefers-reduced-motion: reduce) { " + ", ".join("." + n for n in names)
             + " { animation: none; opacity: 1; } }")
    return "\n".join(s)


def lane(t, y, title, where, orig, orig_note, mutated, mut_note, results, verdict, stamp, note):
    x = LANE_X
    code_w = len(orig) * 8.43
    o = [f'<rect class="box" x="{x}" y="{y}" width="{LANE_W}" height="{LANE_H}" rx="9"/>',
         f'<text x="{x+14}" y="{y+26}" font-size="15" font-weight="bold">{esc(title)}</text>',
         f'<text x="{x+14}" y="{y+46}" class="muted">{esc(where)}</text>',
         f'<text x="{x+14}" y="{y+74}" class="code">{esc(orig)}</text>',
         f'<text x="{x+14}" y="{y+92}" class="muted">{esc(orig_note)}</text>',
         f'<g class="m1"><line class="strike" x1="{x+12}" y1="{y+69}" x2="{x+16+code_w}" y2="{y+69}"/>',
         f'<text x="{x+14}" y="{y+120}" class="code mut">{esc(mutated)}</text>',
         f'<text x="{x+14}" y="{y+138}" class="muted">{esc(mut_note)}</text></g>',
         f'<text x="{x+14}" y="{y+164}" class="muted">tests, run against the mutant</text>']
    for i, r in enumerate(results):
        cx = x + 30 + i * 40
        cls = "fail" if r == "F" else "pass"
        o.append(f'<circle cx="{cx}" cy="{y+186}" r="12" class="pend"/>'
                 f'<circle cx="{cx}" cy="{y+186}" r="12" class="t{i} {cls}"/>'
                 f'<text x="{cx}" y="{y+191}" font-weight="bold" text-anchor="middle" class="t{i}" '
                 f'style="fill:{t["bg"]}">{"✗" if r == "F" else "✓"}</text>')
    color = t["bad"] if stamp == "stamp-k" else t["strong"]
    o.append(f'<g class="v"><rect class="{stamp}" x="{x+14}" y="{y+208}" width="128" height="30" rx="6"/>'
             f'<text x="{x+78}" y="{y+228}" font-size="14" font-weight="bold" text-anchor="middle" style="fill:{color}">{verdict}</text>')
    o.append(lines(x + 14, y + 256, note) + "</g>")
    return "\n".join(o)


def mutant_body(t):
    return "\n".join([
        f'<text x="{W/2}" y="28" text-anchor="middle" font-size="16" font-weight="bold">Change the code, run the tests</text>',
        lane(t, 44, "Killed", "config.py: is a JSON number too large?",
             "math.isinf(value)", "true for +inf and for -inf",
             "value == math.inf", "true for +inf only",
             "PPPFPP", "KILLED", "stamp-k",
             ["a test loads -1e400 and expects", "\"too large\": it fails"]),
        lane(t, 350, "Survived, then proven", "bench/charts.py: the latency axis top",
             "values += ys", "for the medians, then the p99s",
             "values = ys", "keeps the p99s only",
             "PPPPPP", "SURVIVED", "stamp-s",
             ["proof: a median is never above its", "p99, so the code takes the p99s"]),
    ])


write("mutant", 656,
      "Two mutants, drawn as a sketch of six tests: replacing math.isinf(value) with value == math.inf in the config loader is killed by a test that loads -1e400; dropping the medians from the latency chart's axis top survives every test and is proven equivalent, because a median is never above its p99",
      mutant_style, mutant_body)

# ---------------------------------------------------------------- collision
COL_T = 14
STEP = 66
XS = {k: 48 + k * STEP for k in range(5)}  # 2^53 + k
AXIS_Y = 92


def col_style(t):
    s = [f""".axis {{ stroke: {t['muted']}; stroke-width: 1.5; }}
.int {{ fill: {t['bg']}; stroke: {t['muted']}; stroke-width: 1.5; }}
.flt {{ fill: {t['accent']}; }}
.code {{ font-family: {MONO}; font-size: 13px; }}
.hl {{ fill: {t['strong']}; font-weight: bold; }}
.fire {{ fill: {t['bad']}; font-weight: bold; }} .ok {{ fill: {t['good']}; font-weight: bold; }}
.mv {{ stroke: {t['strong']}; stroke-width: 2; fill: none; marker-end: url(#ah2); }}
@keyframes slide {{ 0%, 14% {{ transform: translateX(0); }} 24%, 100% {{ transform: translateX({STEP}px); }} }}
.slide {{ animation: slide {COL_T}s infinite; }}"""]
    for name, at in (("c1", 22), ("c2", 38), ("c3", 54), ("c4", 70)):
        s.append(f"@keyframes {name} {{ 0%, {at-0.01}% {{ opacity: 0; }} {at+2}%, 100% {{ opacity: 1; }} }}"
                 f"\n.{name} {{ animation: {name} {COL_T}s infinite; }}")
    s.append("@media (prefers-reduced-motion: reduce) { .c1, .c2, .c3, .c4 { animation: none; opacity: 1; } "
             f".slide {{ animation: none; transform: translateX({STEP}px); }} }}")
    return "\n".join(s)


def col_body(t):
    o = [f"""<defs><marker id="ah2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{t['strong']}"/></marker></defs>
<text x="{W/2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">Above 2^53, a float holds only</text>
<text x="{W/2}" y="46" text-anchor="middle" font-size="15" font-weight="bold">every second integer</text>
<line class="axis" x1="20" y1="{AXIS_Y}" x2="{W-20}" y2="{AXIS_Y}"/>"""]
    for k, x in XS.items():
        o.append(f'<circle cx="{x}" cy="{AXIS_Y}" r="7" class="int"/>')
        if k % 2 == 0:
            o.append(f'<circle cx="{x}" cy="{AXIS_Y}" r="7" class="flt"/>')
        o.append(f'<text x="{x}" y="{AXIS_Y+26}" text-anchor="middle">{"2^53" if k == 0 else f"+{k}"}</text>')
    o.append(f'<path class="mv c1" d="M{XS[3]} {AXIS_Y-12} Q{(XS[3]+XS[4])/2} {AXIS_Y-36} {XS[4]-3} {AXIS_Y-14}"/>')
    o.append(f'<g class="slide"><circle cx="{XS[3]}" cy="{AXIS_Y}" r="11" fill="none" stroke="{t["strong"]}" stroke-width="2.5"/></g>')
    o.append(f'<circle cx="30" cy="140" r="6" class="flt"/><text x="42" y="145" class="muted">a float exists here</text>'
             f'<circle cx="190" cy="140" r="6" class="int"/><text x="202" y="145" class="muted">an integer only</text>')
    o.append(f'<text x="{W/2}" y="180" text-anchor="middle" class="code hl c1">float(2**53 + 3)</text>'
             f'<text x="{W/2}" y="198" text-anchor="middle" class="code hl c1">== 9007199254740996.0</text>')
    o.append(f"""<g class="c2">
<rect class="box" x="14" y="216" width="332" height="80" rx="8"/>
<text x="28" y="238" font-size="14" font-weight="bold">check x, threshold as an integer</text>
<text x="28" y="260" class="code">threshold 9007199254740995</text>
<text x="28" y="282" class="code">version hash(<tspan class="hl">9007199254740996.0</tspan>)</text>
<rect class="box" x="14" y="306" width="332" height="80" rx="8"/>
<text x="28" y="328" font-size="14" font-weight="bold">check x, threshold as a float</text>
<text x="28" y="350" class="code">threshold 9007199254740996.0</text>
<text x="28" y="372" class="code">version hash(<tspan class="hl">9007199254740996.0</tspan>)</text>
</g>
<text x="{W/2}" y="412" text-anchor="middle" class="hl c3">one name, one version: one identity</text>
<g class="c4">
<text x="{W/2}" y="444" text-anchor="middle">a sample of exactly</text>
<text x="{W/2}" y="462" text-anchor="middle" class="mono">9007199254740996.0</text>
<text x="28" y="490">integer: above 2**53 + 3 → <tspan class="fire">firing</tspan></text>
<text x="28" y="512">float: not above itself → <tspan class="ok">ok</tspan></text>
</g>""")
    return "\n".join(o)


write("identity-collision", 530,
      "Above 2^53 a float holds only every second integer, so 2**53 + 3 rounds to 9007199254740996.0: check x with the integer threshold and check x with that float hashed to one version, so one identity, yet a sample of exactly 9007199254740996.0 fired the first and not the second",
      col_style, col_body)

# ---------------------------------------------------------------- survival chart
GROUPS = [
    ("Tests by a separate author", "type and closure fixes, 19 Dec", [
        ("re-review 3", 5, 17, ""),
        ("re-review 4", 7, 29, ""),
        ("re-review 5", 9, 30, ""),
        ("re-review 6, after the pass", 0, 25, ""),
        ("same review, scanners in tests/", 2, 10, ""),
    ]),
    ("One agent wrote tests and code", "benchmark chart, 20 Dec", [
        ("review", 8, 28, ""),
        ("re-review", 14, 35, ""),
        ("re-review", 24, 53, ""),
    ]),
    ("Same work, roles split, pass added", "the next round", [
        ("the test author's own pass", 4, 23, "own"),
        ("that round's review", 2, 31, ""),
    ]),
    ("Threshold fix, split from the start", "20 Dec", [
        ("review", 1, 30, ""),
    ]),
]
X0, SCALE = 14, 6.4  # 50% = 320 units


def pct(s, n):
    return f"{100 * s / n:.1f}".rstrip("0").rstrip(".")


def chart_style(t):
    return f""".bar {{ fill: {t['accent']}; }} .bar-own {{ fill: none; stroke: {t['accent']}; stroke-width: 2; stroke-dasharray: 4 3; }}
.zero {{ stroke: {t['accent']}; stroke-width: 3; }}
.grid {{ stroke: {t['faint']}; stroke-width: 1; }}"""


def chart_body(t):
    o = [f'<text x="{W/2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">Mutants that survived the tests,</text>',
         f'<text x="{W/2}" y="46" text-anchor="middle" font-size="15" font-weight="bold">on each round\'s fresh code</text>']
    y = 72
    bars = []
    for g, (head, sub, rows) in enumerate(GROUPS):
        y += 20 if g else 8
        o.append(f'<text x="{X0}" y="{y}" font-size="14" font-weight="bold">{esc(head)}</text>')
        o.append(f'<text x="{X0}" y="{y+18}" class="muted">{esc(sub)}</text>')
        y += 30
        for label, s, n, kind in rows:
            o.append(f'<text x="{X0}" y="{y+12}">{esc(label)}</text>')
            o.append(f'<text x="{W-14}" y="{y+12}" text-anchor="end" class="muted">{s} of {n} ({pct(s, n)}%)</text>')
            bars.append((y + 18, s, n, kind))
            y += 40
    top, bottom = 72, y - 4
    grid = []
    for p in range(0, 51, 10):
        gx = X0 + p * SCALE
        grid.append(f'<line class="grid" x1="{gx}" y1="{top}" x2="{gx}" y2="{bottom}"/>'
                    f'<text x="{gx}" y="{bottom+18}" text-anchor="middle" class="muted">{p}%</text>')
    o = o[:2] + grid + o[2:]
    for by, s, n, kind in bars:
        w = 100 * s / n * SCALE
        if s == 0:
            o.append(f'<line class="zero" x1="{X0}" y1="{by}" x2="{X0}" y2="{by+12}"/>')
        else:
            o.append(f'<rect class="{"bar-own" if kind else "bar"}" x="{X0}" y="{by}" width="{w:.1f}" height="12"/>')
    o.append(lines(X0, bottom + 44, ["Dashed: the test author's own count.", "Every other row is a reviewer's count."]))
    return "\n".join(o), bottom + 72


for suffix, t in THEMES.items():
    body, H = chart_body(t)
    (OUT / f"survival{suffix}.svg").write_text(doc(H,
        "Surviving mutants on each round's fresh code. Tests by a separate author: 5 of 17, 7 of 29 and 9 of 30 in three reviews, then 0 of 25 after the in-round mutation pass (2 of 10 in the scanners under tests/). One agent writing tests and code: 8 of 28, 14 of 35, 24 of 53. Roles split again: the test author's pass 4 of 23, that round's review 2 of 31. The threshold fix: 1 of 30",
        chart_style(t), body, t))
print("ok")
