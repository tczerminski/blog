"""Generates the part-6 animations (light and dark): python3 gen.py static/images/gregoreo-6

The layout is 480 px wide with text of at least 16 px, so on a 375 px phone
(an image about 335 px wide) no text is smaller than about 11 px.

Every element is one of three kinds, each with its own @keyframes on the
same period: `show` appears at its step and stays, `move` is a packet in
flight, `flash` marks the step in progress. With prefers-reduced-motion the
animations are off and the base styles are the final frame: every `show`
visible, no packet in flight, no step marked.

The LSNs, entry sizes and the check's version are those of a real run:
gregoreo's store (audit-fixes branch, a MemoryMedium, Refusing notifier)
with one check, cpu_high (job=api, threshold 0.9, debounce 2), fed the
samples 0.5, 0.95, 0.97 and 0.4 of cpu{host="a", job="api"} 15 s apart, one
batch each, a delivery round after each.
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

THEMES = {
    "": dict(bg="#ffffff", fg="#191919", muted="#595959", line="#9a9a9a", box="#f4f4f4",
             ok="#1f6fc9", bad="#a8440f", acc="#f47230", hi="#fde3d2", pk="#ffffff"),
    "-dark": dict(bg="#212121", fg="#e6e6e6", muted="#b0b0b0", line="#6a6a6a", box="#2c2c2c",
                  ok="#6aa8f2", bad="#ffb07f", acc="#f47230", hi="#4a2f20", pk="#212121"),
}
FONT = "'DejaVu Sans', 'Bitstream Vera Sans', Verdana, Arial, Helvetica, sans-serif"
W = 480
FS = 16  # the smallest text anywhere


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def text(x, y, s, cls="", anchor="start", size=FS):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" class="{cls}" text-anchor="{anchor}">{esc(s)}</text>'


def box(x, y, w, h, cls="box"):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="4" class="{cls}"/>'


class Anim:
    """Collects elements with their timing (seconds into one loop of `period`)."""

    def __init__(self, period):
        self.period = period
        self.parts = []
        self.css = []
        self.n = 0

    def pct(self, t):
        return max(0.0, min(100.0, 100.0 * t / self.period))

    def static(self, svg):
        self.parts.append(svg)

    def _cls(self):
        self.n += 1
        return f"k{self.n}"

    def show(self, t, svg, fade=0.4):
        c = self._cls()
        a, b = self.pct(t), self.pct(t + fade)
        self.css.append(f"@keyframes {c}{{0%,{a:.2f}%{{opacity:0}}{b:.2f}%,100%{{opacity:1}}}}"
                        f".{c}{{animation:{c} {self.period}s linear infinite}}")
        self.parts.append(f'<g class="{c}">{svg}</g>')

    def flash(self, t0, t1, svg, fade=0.3):
        c = self._cls()
        a, b, d, e = (self.pct(x) for x in (t0, t0 + fade, t1, t1 + fade))
        self.css.append(f"@keyframes {c}{{0%,{a:.2f}%{{opacity:0}}{b:.2f}%,{d:.2f}%{{opacity:1}}{e:.2f}%,100%{{opacity:0}}}}"
                        f".{c}{{opacity:0;animation:{c} {self.period}s linear infinite}}")
        self.parts.append(f'<g class="{c}">{svg}</g>')

    def until(self, t, svg, fade=0.3):
        """Visible from the start of the loop until t: a state a later step replaces."""
        c = self._cls()
        a, b = self.pct(t), self.pct(t + fade)
        self.css.append(f"@keyframes {c}{{0%,{a:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}}}"
                        f".{c}{{opacity:0;animation:{c} {self.period}s linear infinite}}")
        self.parts.append(f'<g class="{c}">{svg}</g>')

    def move(self, t0, t1, dx, dy, svg, linger=0.5):
        """A packet: appears at t0, travels (dx, dy) until t1, stays `linger` s, vanishes."""
        c = self._cls()
        a, b, e = self.pct(t0), self.pct(t1), self.pct(t1 + linger)
        kf = (f"0%,{max(a - 0.01, 0):.2f}%{{opacity:0;transform:translate(0px,0px)}}"
              f"{a:.2f}%{{opacity:1;transform:translate(0px,0px)}}"
              f"{b:.2f}%,{e:.2f}%{{opacity:1;transform:translate({dx}px,{dy}px)}}"
              f"{min(e + 0.5, 100):.2f}%,100%{{opacity:0;transform:translate({dx}px,{dy}px)}}")
        self.css.append(f"@keyframes {c}{{{kf}}}.{c}{{opacity:0;animation:{c} {self.period}s linear infinite}}")
        self.parts.append(f'<g class="{c}">{svg}</g>')

    def write(self, name, h, title):
        for suffix, t in THEMES.items():
            style = (
                f"text{{font-family:{FONT};fill:{t['fg']}}}"
                f".m{{fill:{t['muted']}}}.ok{{fill:{t['ok']}}}.bad{{fill:{t['bad']}}}.b{{font-weight:bold}}"
                f".box{{fill:{t['box']};stroke:{t['line']};stroke-width:1}}"
                f".ln{{stroke:{t['line']};stroke-width:1.2;fill:none}}"
                f".dash{{stroke:{t['line']};stroke-width:1.4;stroke-dasharray:5 4;fill:none}}"
                f".cause{{stroke:{t['acc']};stroke-width:2;fill:none}}"
                f".pk{{fill:{t['pk']};stroke:{t['fg']};stroke-width:1.4}}"
                f".pkok{{fill:{t['pk']};stroke:{t['ok']};stroke-width:2}}"
                f".act{{fill:none;stroke:{t['acc']};stroke-width:2.5}}"
                f".hi{{fill:{t['hi']}}}.mark{{fill:{t['acc']}}}.acc{{fill:{t['acc']}}}"
                + "".join(self.css)
                + "@media (prefers-reduced-motion: reduce){*{animation:none !important}}"
            )
            body = "\n".join(self.parts)
            doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img">\n'
                   f"<title>{esc(title)}</title>\n<style>{style}</style>\n"
                   f'<rect width="{W}" height="{h}" fill="{t["bg"]}"/>\n{body}\n</svg>\n')
            (OUT / f"{name}{suffix}.svg").write_text(doc)


def pill(x, y, label, cls="pk", w=None):
    w = w or (len(label) * 10 + 20)
    return (f'<rect x="{x:g}" y="{y:g}" width="{w}" height="26" rx="13" class="{cls}"/>'
            + text(x + w / 2, y + 19, label, anchor="middle"))


def arrow_down(x, y0, y1, cls="ln"):
    return (f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1 - 6}" class="{cls}"/>'
            f'<path d="M{x - 5},{y1 - 8} L{x},{y1} L{x + 5},{y1 - 8}" class="{cls}"/>')


# ------------------------------------------------------------- one request
def request_flow():
    a = Anim(24)
    a.static(text(16, 28, "One sample, from remote write to explain", "b", size=18))

    def active(t0, t1, x, y, w, h):
        a.flash(t0, t1, f'<rect x="{x - 3}" y="{y - 3}" width="{w + 6}" height="{h + 6}" rx="6" class="act"/>')

    # 1. The sender.
    a.static(box(16, 46, 400, 66) + text(28, 70, "Prometheus / vmagent", "b"))
    a.static(text(28, 96, 'cpu{host="a", job="api"} = 0.97', "m"))
    active(0.4, 2.0, 16, 46, 400, 66)
    a.static(arrow_down(216, 112, 138))
    a.move(0.8, 1.9, 0, 20, pill(126, 106, "POST /api/v1/write", "pk", 180), linger=0.2)

    a.parts.append('<g transform="translate(0,26)">')

    # 2. ingest decides, tentatively, before the write.
    a.static(box(16, 114, 400, 96) + text(28, 138, "ingest", "b"))
    a.show(2.0, text(28, 164, "registry.record: SampleAppended"))
    a.show(2.6, text(28, 190, "cpu_high: phase and alert → FIRING"))
    active(2.0, 3.8, 16, 114, 400, 96)
    a.static(arrow_down(216, 210, 236))

    # 3. One WAL record, one sync: the sample and its decisions.
    a.static(box(16, 238, 400, 128) + text(28, 262, "WAL: one record", "b"))
    a.show(3.8, text(28, 290, "@420 SampleAppended 0.97"))
    a.show(4.4, text(28, 316, "@445 phase PENDING → FIRING") + text(404, 316, "BACK 25", "acc", "end"))
    a.show(5.0, text(28, 342, "@498 alert OK → FIRING") + text(404, 342, "BACK 78", "acc", "end"))
    a.show(5.8, text(404, 262, "synced", "ok", "end"))
    active(3.8, 6.4, 16, 238, 400, 128)
    a.static(arrow_down(216, 366, 392))

    # 4. Only after the sync does state change.
    a.static(box(16, 394, 400, 40) + text(28, 420, "apply", "b"))
    a.show(6.4, text(84, 420, "state changes, after the sync", "ok"))
    active(6.4, 8.0, 16, 394, 400, 40)
    a.static(arrow_down(216, 434, 460))

    # 5. The audit: one write, one sync; then the answer.
    a.static(box(16, 462, 400, 102) + text(28, 486, "audit.log: one write", "b"))
    a.show(8.0, text(28, 512, "@420 phase → FIRING, sample 0.97"))
    a.show(8.5, text(28, 538, "@420 alert → FIRING, sample 0.97"))
    a.show(9.2, text(404, 486, "synced", "ok", "end"))
    active(8.0, 9.8, 16, 462, 400, 102)
    a.move(9.8, 11.4, 0, -446, pill(420, 500, "204", "pkok", 52), linger=0.4)
    a.show(11.6, text(446, 44, "204", "ok", "middle"))

    # 6. Two readers follow the audit on their own.
    a.static(f'<path d="M108,564 L108,606" class="dash"/><path d="M324,564 L324,606" class="dash"/>')
    a.static(box(16, 608, 192, 92) + text(28, 632, "query / explain", "b"))
    a.static(box(224, 608, 192, 92) + text(236, 632, "deliver", "b"))
    a.show(12.6, text(28, 658, "reads audit.log") + text(28, 684, "why it fired: @420", "m"))
    a.show(13.4, text(236, 658, "reads audit.log") + text(236, 684, "one journal line", "m"))
    active(12.6, 15.0, 16, 608, 192, 92)
    active(13.4, 15.0, 224, 608, 192, 92)
    a.show(15.0, text(216, 728, "no process calls another", "m", "middle"))
    a.parts.append("</g>")
    a.write("request-flow", 770,
            "One sample through gregoreo: cpu{host=\"a\"} = 0.97 arrives by remote write; ingest decides, before the write, phase PENDING to FIRING and alert OK to FIRING; one WAL record holds the sample at 420 and both decisions at 445 and 498, each naming 420, synced once; then apply changes the state; audit.log gets both decisions with the sample's value, synced; then the sender gets 204; query and deliver follow audit.log on their own")


# ------------------------------------------------------------- replay
def replay():
    a = Anim(26)
    a.static(text(16, 28, "A restart: the same apply over the log", "b", size=18))

    # The state the log rebuilds, top; it is lost at the crash.
    a.static(box(16, 44, 448, 104) + text(28, 68, 'cpu_high on cpu{host="a"}', "b"))
    a.static(text(28, 94, "phase", "m") + text(28, 120, "alert", "m") + text(240, 94, "problem", "m"))
    a.until(1.6, text(100, 94, "FIRING") + text(100, 120, "FIRING") + text(320, 94, "delivery failing"))
    a.flash(1.6, 3.4, text(240, 136, "crash: memory gone", "bad", "middle"))

    rows = [  # (lsn, text, cause lsn)
        (170, "ConfigApplied cpu_high", None),
        (245, "SeriesDefined cpu{host=\"a\"}", None),
        (283, "SampleAppended 0.5", None),
        (325, "SampleAppended 0.95", None),
        (350, "phase OK → PENDING", 325),
        (420, "SampleAppended 0.97", None),
        (445, "phase PENDING → FIRING", 420),
        (498, "alert OK → FIRING", 420),
        (543, "DeliveryFailing", None),
    ]
    Y0, DY = 206, 30
    a.static(text(28, 180, "the WAL, read back", "b"))
    ys = {lsn: Y0 + i * DY for i, (lsn, _, _) in enumerate(rows)}
    T0, STEP = 3.4, 1.6
    at = {lsn: T0 + i * STEP for i, (lsn, _, _) in enumerate(rows)}

    # A cursor over the row being applied, drawn under the rows' text.
    for lsn, t in at.items():
        y = ys[lsn]
        a.flash(t, t + STEP, f'<rect x="16" y="{y - 20}" width="448" height="28" rx="4" class="hi"/>'
                             f'<rect x="16" y="{y - 20}" width="4" height="28" class="mark"/>')
    for lsn, label, _ in rows:
        a.static(text(28, ys[lsn], f"@{lsn}", "m") + text(84, ys[lsn], label))
    # A sample that decides: apply runs the check on it, and the state moves
    # there (TimeSeriesStore._dispatch, case SampleAppended).
    a.flash(at[325], at[325] + STEP, text(240, 136, "0.95 decides: OK → PENDING", "acc", "middle"))
    a.flash(at[420], at[420] + STEP, text(240, 136, "0.97 decides: phase, alert → FIRING", "acc", "middle"))
    # A recorded decision moves nothing (case SeriesPhaseChanged |
    # AlertChanged): it is the written record of what its sample decided,
    # and it names that sample.
    for lsn, label, cause in rows:
        if cause is None:
            continue
        y, yc = ys[lsn], ys[cause]
        x = 412 if lsn != 498 else 434
        a.show(at[lsn], f'<path d="M{x + 8},{y - 6} L{x},{y - 6} L{x},{yc - 6} L{x + 8},{yc - 6}" class="cause"/>'
                        f'<circle cx="{x + 8}" cy="{yc - 6}" r="3.5" class="acc"/>')
        a.flash(at[lsn], at[lsn] + STEP, text(240, 136, f"written with its sample @{cause}", "acc", "middle"))
    a.show(at[350], text(402, ys[350] - 12, "BACK 25", "acc", "end"))

    # The state, step by step: it moves at the sample, never at a recorded decision.
    phase = [(at[245], at[325], "OK"), (at[325], at[420], "PENDING")]
    for t0, t1, s in phase:
        a.flash(t0, t1, text(100, 94, s), fade=0.2)
    a.show(at[420], text(100, 94, "FIRING"), fade=0.2)
    a.flash(at[245], at[420], text(100, 120, "OK"), fade=0.2)
    a.show(at[420], text(100, 120, "FIRING"), fade=0.2)
    a.flash(at[170], at[543], text(320, 94, "none"), fade=0.2)
    a.show(at[543], text(320, 94, "delivery failing", "bad"), fade=0.2)

    end = at[543] + STEP
    a.show(end, text(28, 496, "the state as before the crash: the same", "ok")
                + text(28, 522, "facts, in the same order, through the same apply", "ok"))
    a.write("replay", 540,
            'A restart after a crash: the same apply reads the WAL back; the state moves at the samples, PENDING at 0.95 (325) and FIRING at 0.97 (420), while the recorded decisions at 350, 445 and 498 name those samples; DeliveryFailing at 543 restores the problem, and the state ends as before the crash')


# ------------------------------------------------------------- one writer, N readers
def one_writer():
    a = Anim(16)
    a.static(text(16, 28, "One writer, many readers", "b", size=18))

    # Requests decoded on their own threads wait in the writer's queue.
    for i, t in enumerate((0.4, 0.8, 1.2)):
        y = 46 + i * 32
        a.move(t, 2.0, 132, 0, pill(16, y, f"request {i + 1}", "pk", 120), linger=0.3)
    a.static(box(270, 44, 194, 92) + text(282, 68, "writer thread", "b"))
    a.show(2.4, text(282, 94, "one batch,"))
    a.show(2.8, text(282, 120, "one record, one sync"))
    a.flash(2.0, 4.6, '<rect x="267" y="41" width="200" height="98" rx="6" class="act"/>')

    # The two files: what is there, then the batch's record and audit write.
    X0 = 96
    a.static(text(16, 184, "WAL", "b") + text(16, 228, "audit", "b"))
    a.static(box(X0, 164, 368, 30) + f'<rect x="{X0}" y="164" width="220" height="30" rx="4" class="hi"/>')
    a.static(box(X0, 208, 368, 30) + f'<rect x="{X0}" y="208" width="170" height="30" rx="4" class="hi"/>')
    a.static(f'<line x1="366" y1="136" x2="366" y2="160" class="ln"/>')
    a.show(3.2, f'<rect x="{X0 + 220}" y="164" width="70" height="30" class="mark"/>')
    a.show(3.9, f'<rect x="{X0 + 170}" y="208" width="34" height="30" class="mark"/>')

    def cursor(t0, t1, x0, x1, y, label, dx=0, above=False):
        def mark(x):
            return (f'<line x1="{x}" y1="{y - 4}" x2="{x}" y2="{y + 34}" class="cause"/>'
                    + text(x + dx, y - 8 if above else y + 54, label, "acc", "middle"))
        a.move(t0, t1, x1 - x0, 0, mark(x0), linger=0.6)
        a.show(t1 + 0.6, mark(x1), fade=0.1)

    # query follows the audit, deliver the audit, verify reads the WAL whole.
    cursor(4.6, 6.0, X0 + 150, X0 + 204, 208, "q", 10)
    cursor(5.2, 7.0, X0 + 100, X0 + 204, 208, "d", -10)
    cursor(6.0, 11.0, X0, X0 + 290, 164, "v", 10, above=True)
    a.static(text(16, 296, "q  query: follows audit.log", "m"))
    a.static(text(16, 322, "d  deliver: follows audit.log", "m"))
    a.static(text(16, 348, "v  verify: reads every segment", "m"))
    a.show(11.8, text(16, 384, "read-only, no lock, no request to ingest", "ok"))
    a.write("one-writer", 400,
            "One writer, many readers: three requests reach the writer thread and become one batch, one "
            "WAL record and one sync, then one audit write; query follows audit.log, deliver follows "
            "audit.log, and verify reads every segment, each at its own position, read-only, with no lock and no "
            "request to ingest")


request_flow()
replay()
one_writer()
