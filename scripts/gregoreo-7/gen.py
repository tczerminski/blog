"""Generates the gregoreo part 7 SVGs, light and dark: python3 gen.py static/images/gregoreo-7

Every figure is 360 units wide and no text is smaller than 13 units. The blog's
column is about 311 px wide on a 375 px phone, so 13 units show as about 11 px.

Both figures are step animations in CSS only. Each element's base style is its
look in the last frame, and an animation overrides it while it runs, so a
renderer without CSS animations and a reader who asked for reduced motion both
see the final frame. Every step lights its numbered caption while it runs.
"""
import pathlib, sys

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
W = 360
FONT = "'DejaVu Sans', 'Bitstream Vera Sans', Verdana, Arial, Helvetica, sans-serif"
MONO = "'DejaVu Sans Mono', Menlo, Consolas, monospace"
THEMES = {
    "": dict(bg="#ffffff", fg="#191919", muted="#595959", faint="#e0e0e0",
             accent="#f47230", strong="#a8440f", soft="#fde3d2",
             good="#2f7d4f", bad="#c0392b", box="#fafafa"),
    "-dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", faint="#3a3a3a",
                  accent="#ffb07f", strong="#ff9a5c", soft="#4a3326",
                  good="#6cc58f", bad="#ff7b6b", box="#2a2a2a"),
}
STEP_S = 3  # seconds a step is shown


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def window(name, a, b, n):
    """Visible from step a up to (not including) step b, of n steps; b == n
    holds to the end of the loop. The base opacity is the last frame's."""
    t = n * STEP_S
    pa, pb = 100 * a / n, 100 * b / n
    if b == n:
        frames = (f"0%, {max(pa - 0.01, 0):.2f}% {{ opacity: 0; }} "
                  f"{pa + 0.5:.2f}%, 100% {{ opacity: 1; }}") if a else "0%, 100% { opacity: 1; }"
        base = 1
    else:
        lead = f"0%, {pa - 0.01:.2f}% {{ opacity: 0; }} " if a else ""
        frames = (f"{lead}{pa + 0.5 if a else 0:.2f}%, {pb - 0.5:.2f}% {{ opacity: 1; }} "
                  f"{pb:.2f}%, 100% {{ opacity: 0; }}")
        base = 0
    return (f"@keyframes {name} {{ {frames} }}\n"
            f".{name} {{ opacity: {base}; animation: {name} {t}s infinite; }}")


def common_style(t, n, windows):
    s = [f""".mono {{ font-family: {MONO}; white-space: pre; }}
.muted {{ fill: {t['muted']}; }}
.box {{ fill: {t['box']}; stroke: {t['muted']}; stroke-width: 1.2; }}
.cell {{ fill: {t['soft']}; stroke: {t['strong']}; stroke-width: 2; }}
.val {{ font-family: {MONO}; font-size: 15px; font-weight: bold; fill: {t['strong']}; }}
.chip {{ fill: {t['box']}; stroke: {t['strong']}; stroke-width: 1.5; }}
.bad {{ fill: {t['bad']}; font-weight: bold; }}
.badline {{ fill: none; stroke: {t['bad']}; stroke-width: 2; stroke-dasharray: 5 3; }}
.good {{ fill: {t['good']}; font-weight: bold; }}
.ptr {{ stroke: {t['strong']}; stroke-width: 2; fill: none; marker-end: url(#ap); }}
.sep {{ stroke: {t['faint']}; stroke-width: 1.5; }}
.lit {{ fill: {t['soft']}; stroke: {t['accent']}; stroke-width: 2; }}
.num {{ font-weight: bold; fill: {t['strong']}; }}"""]
    s += [window(f"h{k}", k, k + 1, n) for k in range(n)]
    s += [window(name, a, b, n) for name, (a, b) in windows.items()]
    s.append("@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }")
    return "\n".join(s)


def doc(h, title, style, body, t):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img">
<title>{esc(title)}</title>
<style>
text {{ font-family: {FONT}; fill: {t['fg']}; font-size: 13px; }}
{style}
</style>
<rect width="{W}" height="{h}" fill="{t['bg']}"/>
<defs><marker id="ap" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{t['strong']}"/></marker></defs>
{body}
</svg>
"""


def captions(y0, rows):
    """Numbered step captions, always readable; the running step's row lights."""
    out = []
    for k, row in enumerate(rows):
        y = y0 + k * 24
        out.append(f'<rect class="lit h{k}" x="8" y="{y - 16}" width="{W - 16}" height="22" rx="5"/>')
        out.append(f'<text x="16" y="{y}" class="num">{k + 1}</text>'
                   f'<text x="34" y="{y}">{esc(row)}</text>')
    return "\n".join(out)


def write(name, h, title, n, windows, body_fn):
    for suffix, t in THEMES.items():
        (OUT / f"{name}{suffix}.svg").write_text(doc(h, title, common_style(t, n, windows), body_fn(t), t))


# ---------------------------------------------------------------- late binding
LATE_N = 5
LATE_WINDOWS = {
    "c0": (0, 5), "c1": (1, 5), "c2": (2, 5),
    "v0": (0, 1), "v1": (1, 2), "v2": (2, 5),
    "called": (3, 5), "fix": (4, 5),
}
LANES = ["versions", "states", "events"]


def late_body(t):
    o = [f'<text x="{W/2}" y="26" text-anchor="middle" font-size="16" font-weight="bold">Three closures, one variable</text>',
         '<text x="14" y="54" class="mono">for lane in ["versions", ...]:</text>',
         '<text x="14" y="72" class="mono" xml:space="preserve">    closures.append(lambda: lane)</text>',
         '<text x="214" y="120" class="muted">the loop\'s variable</text>',
         '<rect class="cell" x="214" y="128" width="132" height="46" rx="8"/>',
         '<text x="226" y="146" class="mono muted">lane</text>']
    for k, value in enumerate(LANES):
        o.append(f'<text x="280" y="166" text-anchor="middle" class="val v{k}">"{value}"</text>')
    for k in range(3):
        y = 92 + 42 * k
        o.append(f'<g class="c{k}"><rect class="box" x="14" y="{y}" width="124" height="34" rx="7"/>'
                 f'<text x="76" y="{y + 22}" text-anchor="middle" class="mono">lambda #{k + 1}</text>'
                 f'<path class="ptr" d="M140 {y + 17} L210 {151 + (k - 1) * 8}"/></g>')
    o.append('<g class="called"><text x="14" y="234" class="muted">called after the loop:</text>')
    for k in range(3):
        x = 14 + 112 * k
        o.append(f'<rect class="chip" x="{x}" y="244" width="104" height="28" rx="6"/>'
                 f'<text x="{x + 52}" y="263" text-anchor="middle" class="mono">#{k + 1} "events"</text>')
    o.append("</g>")
    o.append('<line class="sep" x1="14" y1="292" x2="346" y2="292"/>')
    o.append('<text x="14" y="316" font-weight="bold">The fix: a default, evaluated at def</text>')
    o.append('<g class="fix"><text x="14" y="340" class="mono">lambda lane=lane: lane</text>')
    for k, value in enumerate(LANES):
        x = 14 + 112 * k
        o.append(f'<rect class="box" x="{x}" y="354" width="104" height="48" rx="7"/>'
                 f'<text x="{x + 52}" y="373" text-anchor="middle" class="mono">#{k + 1} lane=</text>'
                 f'<text x="{x + 52}" y="393" text-anchor="middle" class="val">"{value}"</text>'
                 f'<text x="{x + 52}" y="424" text-anchor="middle" class="good">→ {value}</text>')
    o.append("</g>")
    o.append(captions(466, [
        'lane is "versions": closure #1 is made',
        'lane is "states": closure #2 is made',
        'lane is "events": closure #3 is made',
        'each reads lane when called: "events"',
        "a default keeps its own turn's value",
    ]))
    return "\n".join(o)


write("late-binding", 574,
      'Three closures made in a loop over "versions", "states" and "events" all point at one variable, '
      'lane, so called after the loop each returns "events"; with a default argument, lambda lane=lane: lane, '
      "each keeps the value of its own turn and they return versions, states, events",
      LATE_N, LATE_WINDOWS, late_body)

# ---------------------------------------------------------------- scopes
# The post's nonlocal example: replay_without([10, 20], [5, 15, 25]) raises,
# replay(...) returns 2. In replay_without no closure reads the outer
# `crossed` (cross assigns its own), so CPython makes no cell for it: the
# outer frame holds a plain local.
SCOPE_N = 5
SCOPE_WINDOWS = {
    "err": (1, 5),
    "k0": (0, 3), "k1": (3, 4), "k2": (4, 5),
    "a5": (0, 3), "a15": (3, 4), "a25": (4, 5),
    "ret": (4, 5),
}


def scope_body(t):
    o = [f'<text x="{W/2}" y="26" text-anchor="middle" font-size="16" font-weight="bold">A closure holds a cell, not a value</text>',
         # Panel A: replay_without, no nonlocal.
         '<text x="14" y="56" font-weight="bold">replay_without(): no nonlocal</text>',
         '<rect class="box" x="14" y="68" width="150" height="54" rx="8"/>',
         '<text x="24" y="88" class="muted">outer frame</text>',
         '<text x="24" y="110" class="mono">crossed = 0</text>',
         '<rect class="box" x="186" y="68" width="160" height="54" rx="8"/>',
         '<text x="196" y="88" class="muted">cross(5) frame</text>',
         '<rect class="badline" x="192" y="95" width="148" height="21" rx="5"/>',
         '<text x="200" y="110" class="mono">crossed: unbound</text>',
         '<text x="186" y="144" class="bad err">UnboundLocalError</text>',
         '<line class="sep" x1="14" y1="162" x2="346" y2="162"/>',
         # Panel B: replay, nonlocal crossed shares one cell.
         '<text x="14" y="190" font-weight="bold">replay(): nonlocal crossed</text>',
         '<rect class="box" x="14" y="204" width="150" height="54" rx="8"/>',
         '<text x="24" y="224" class="muted">outer frame</text>',
         '<text x="24" y="246" class="mono">crossed</text>',
         '<path class="ptr" d="M88 242 L210 228"/>',
         '<rect class="cell" x="214" y="204" width="132" height="46" rx="8"/>',
         '<text x="226" y="232" class="muted">cell</text>',
         '<text x="300" y="233" text-anchor="middle" class="val k0">0</text>',
         '<text x="300" y="233" text-anchor="middle" class="val k1">1</text>',
         '<text x="300" y="233" text-anchor="middle" class="val k2">2</text>',
         '<rect class="box" x="14" y="272" width="150" height="72" rx="8"/>',
         '<text x="24" y="292" font-weight="bold">cross</text>',
         '<text x="24" y="312" class="mono muted">nonlocal crossed</text>',
         '<text x="24" y="332" class="mono">crossed += 1</text>',
         '<path class="ptr" d="M166 300 L276 254"/>',
         '<rect class="chip" x="214" y="282" width="132" height="28" rx="6"/>',
         '<text x="280" y="301" text-anchor="middle" class="mono a5">cross(5)</text>',
         '<text x="280" y="301" text-anchor="middle" class="mono a15">cross(15)</text>',
         '<text x="280" y="301" text-anchor="middle" class="mono a25">cross(25)</text>',
         '<text x="214" y="334" class="good ret">returns 2</text>',
         captions(376, [
             "cross assigns crossed: its own local",
             "cross(5) reads it unset: UnboundLocalError",
             "nonlocal: one cell; cross(5) leaves 0",
             "cross(15) passes 10: the cell holds 1",
             "cross(25) passes 20: replay() returns 2",
         ])]
    return "\n".join(o)


write("scopes", 484,
      "The nonlocal example step by step. In replay_without(), cross assigns crossed, so crossed is cross's "
      "own local, and cross(5) reads it before it is set: UnboundLocalError. In replay(), nonlocal crossed "
      "makes the outer frame and cross share one cell; cross(5) leaves it at 0, cross(15) passes 10 and sets "
      "it to 1, cross(25) passes 20 and sets it to 2, and replay() returns 2",
      SCOPE_N, SCOPE_WINDOWS, scope_body)
