"""Generates the part-3 animations (light and dark): python3 gen.py static/images/gregoreo-3

The layout is 480 px wide with text of at least 16 px, so on a 375 px phone
(an image about 335 px wide) no text is smaller than about 11 px.

Every element is one of three kinds, each with its own @keyframes on the
same period: `show` appears at its step and stays, `move` is a packet in
flight, `flash` marks the step in progress. With prefers-reduced-motion the
animations are off and the base styles are the final frame: every `show`
visible, no packet in flight, no step marked.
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

    def move(self, t0, t1, dx, svg, linger=0.5, fade_at=None):
        """A packet: appears at t0, travels dx px until t1, stays `linger` s, vanishes.

        fade_at (a fraction of the way) makes it vanish on the way: a lost answer."""
        c = self._cls()
        a = self.pct(t0)
        if fade_at is None:
            b, e = self.pct(t1), self.pct(t1 + linger)
            kf = (f"0%,{max(a - 0.01, 0):.2f}%{{opacity:0;transform:translate(0px,0px)}}"
                  f"{a:.2f}%{{opacity:1;transform:translate(0px,0px)}}"
                  f"{b:.2f}%,{e:.2f}%{{opacity:1;transform:translate({dx}px,0px)}}"
                  f"{min(e + 0.5, 100):.2f}%,100%{{opacity:0;transform:translate({dx}px,0px)}}")
        else:
            tf = t0 + (t1 - t0) * fade_at
            b, e = self.pct(tf), self.pct(tf + 0.6)
            kf = (f"0%,{max(a - 0.01, 0):.2f}%{{opacity:0;transform:translate(0px,0px)}}"
                  f"{a:.2f}%{{opacity:1;transform:translate(0px,0px)}}"
                  f"{b:.2f}%{{opacity:1;transform:translate({dx * fade_at:.1f}px,0px)}}"
                  f"{e:.2f}%,100%{{opacity:0;transform:translate({dx * fade_at:.1f}px,0px)}}")
        self.css.append(f"@keyframes {c}{{{kf}}}.{c}{{opacity:0;animation:{c} {self.period}s linear infinite}}")
        self.parts.append(f'<g class="{c}">{svg}</g>')

    def write(self, name, h, title):
        for suffix, t in THEMES.items():
            style = (
                f"text{{font-family:{FONT};fill:{t['fg']}}}"
                f".m{{fill:{t['muted']}}}.ok{{fill:{t['ok']}}}.bad{{fill:{t['bad']}}}.b{{font-weight:bold}}"
                f".box{{fill:{t['box']};stroke:{t['line']};stroke-width:1}}"
                f".ln{{stroke:{t['line']};stroke-width:1.2;fill:none}}"
                f".dash{{stroke:{t['line']};stroke-width:1.2;stroke-dasharray:5 4;fill:none}}"
                f".pk{{fill:{t['pk']};stroke:{t['fg']};stroke-width:1.4}}"
                f".pkok{{fill:{t['pk']};stroke:{t['ok']};stroke-width:2}}"
                f".pkbad{{fill:{t['pk']};stroke:{t['bad']};stroke-width:2}}"
                f".dot{{fill:{t['ok']}}}.hollow{{fill:{t['pk']};stroke:{t['muted']};stroke-width:2}}"
                f".xl{{stroke:{t['bad']};stroke-width:2.4}}.gap{{fill:{t['bad']};opacity:0.18}}"
                f".thr{{stroke:{t['acc']};stroke-width:2;stroke-dasharray:6 4}}"
                f".cur{{stroke:{t['acc']};stroke-width:2}}.hi{{fill:{t['hi']}}}.mark{{fill:{t['acc']}}}"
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


def caption(a, y, t0, t1, s, cls=""):
    """A step's caption (one line, or a list of lines 26 px apart): shows at t0
    and stays; marked as the step in progress until t1."""
    lines = [s] if isinstance(s, str) else s
    h = 25 + 26 * (len(lines) - 1)
    a.flash(t0, t1, f'<rect x="8" y="{y - 18}" width="{W - 16}" height="{h}" rx="4" class="hi"/>'
                    f'<rect x="8" y="{y - 18}" width="4" height="{h}" class="mark"/>')
    a.show(t0, "".join(text(20, y + 26 * i, line, cls) for i, line in enumerate(lines)))


# ------------------------------------------------------------- status codes
def status_codes():
    a = Anim(24)
    a.static(text(16, 28, "What a sender does with the answer", "b", size=18))
    SX, RX, BW = 16, 344, 120  # sender box, receiver box, box width
    lanes = [
        (52, "gregoreo: body can't be decoded", "gregoreo"),
        (190, "gregoreo: writer's queue is full", "gregoreo"),
        (328, "a relay answering 502 instead", "relay"),
    ]
    for y, label, recv in lanes:
        a.static(text(16, y + 16, label, "m"))
        a.static(f'<rect x="{SX}" y="{y + 26}" width="{BW}" height="44" rx="4" class="box"/>' + text(SX + BW / 2, y + 54, "sender", "b", "middle"))
        a.static(f'<rect x="{RX}" y="{y + 26}" width="{BW}" height="44" rx="4" class="box"/>' + text(RX + BW / 2, y + 54, recv, "b", "middle"))
        a.static(f'<line x1="{SX + BW}" y1="{y + 48}" x2="{RX}" y2="{y + 48}" class="dash"/>')

    def req(t, y, label="batch 1"):
        a.move(t, t + 1.2, 116, pill(SX + BW + 6, y + 22, label), linger=0.2)

    def ans(t, y, code, cls):
        a.move(t, t + 1.0, -116, pill(RX - 62, y + 48, code, cls, 56), linger=0.4)

    # Lane 1: 400, dropped; batch 2 goes and gets 204.
    y = 52
    req(0.5, y); ans(1.9, y, "400", "pkbad")
    caption(a, y + 94, 3.3, 5.0, "400: batch 1 dropped, never resent", "bad")
    req(5.0, y, "batch 2"); ans(6.4, y, "204", "pkok")
    caption(a, y + 120, 7.8, 9.0, "batch 2 goes next: 204, written", "ok")
    # Lane 2: 503, backoff, the same batch again, 204.
    y = 190
    req(9.0, y); ans(10.4, y, "503", "pkbad")
    caption(a, y + 94, 11.8, 13.0, "503: kept, backoff, batch 2 waits", "m")
    req(13.0, y); ans(14.4, y, "204", "pkok")
    caption(a, y + 120, 15.8, 16.6, "batch 1 resent: 204, written", "ok")
    # Lane 3: 502 for a body that can never decode: resent for ever.
    y = 328
    for i in range(3):
        t = 16.6 + i * 1.9
        req(t, y); ans(t + 1.0, y, "502", "pkbad")
    caption(a, y + 94, 18.0, 22.4, ["502 again and again: batch 1 is", "resent for ever, batch 2 never goes"], "bad")
    a.write("status-codes", 470,
            "A sender reads only the status code: after a 400 it drops batch 1 and sends batch 2, which gets a 204; "
            "after a 503 it backs off and resends batch 1, which gets a 204; a relay that answers 502 to a body it "
            "can't decode gets that body resent for ever, and batch 2 never goes")


# ------------------------------------------------------------- duplicate resend
def duplicate_resend():
    a = Anim(20)
    a.static(text(16, 28, "A resend after a lost answer", "b", size=18))
    PX, PW, GX, GW = 16, 128, 264, 200
    a.static(f'<rect x="{PX}" y="50" width="{PW}" height="60" rx="4" class="box"/>' + text(PX + PW / 2, 86, "Prometheus", "b", "middle"))
    a.static(f'<rect x="{GX}" y="50" width="{GW}" height="226" rx="4" class="box"/>' + text(GX + 12, 74, "gregoreo", "b"))
    a.static(text(GX + 12, 102, "WAL", "m"))
    a.static(text(GX + 12, 186, "checks", "m"))
    a.static(f'<line x1="{PX + PW}" y1="80" x2="{GX}" y2="80" class="dash"/>')

    batch = pill(PX + PW + 4, 56, "batch", "pk", 64)
    a.move(0.5, 1.7, 48, batch, linger=0.2)
    a.show(1.9, text(GX + 12, 126, "cpu@10 = 0.93"))
    a.show(2.1, text(GX + 12, 148, "cpu@20 = 0.97"))
    a.show(2.6, text(GX + 12, 210, "saw @10, @20 once"))
    caption(a, 316, 1.9, 4.0, "1. Written; the checks see both samples", "")
    a.move(4.0, 5.4, -60, pill(GX - 58, 84, "204", "pkok", 52), fade_at=0.55)
    a.flash(4.9, 7.0, f'<line x1="180" y1="88" x2="196" y2="104" class="xl"/><line x1="180" y1="104" x2="196" y2="88" class="xl"/>')
    caption(a, 342, 5.0, 7.0, "2. The 204 is lost on the way (timeout)", "bad")
    a.move(7.0, 8.2, 48, batch, linger=0.2)
    caption(a, 368, 7.0, 9.0, "3. Prometheus resends the same batch", "")
    a.show(9.0, text(GX + 150, 126, "dup", "ok"))
    a.show(9.3, text(GX + 150, 148, "dup", "ok"))
    a.show(9.6, text(GX + 12, 236, "2 duplicates,", "ok") + text(GX + 12, 258, "nothing written", "ok"))
    caption(a, 394, 9.0, 11.6, "4. Same series, time and bits: duplicates", "ok")
    a.move(11.6, 12.8, -60, pill(GX - 58, 84, "204", "pkok", 52), linger=0.8)
    caption(a, 420, 13.4, 16.0, "5. 204; the checks saw nothing twice", "ok")
    a.write("duplicate-resend", 440,
            "Prometheus sends a batch, gregoreo writes it to the WAL and its checks see both samples once, but the "
            "204 is lost; Prometheus resends the same batch, gregoreo finds each sample already held with the same "
            "series, time and value bit for bit, counts 2 duplicates, writes nothing and answers 204")


# ------------------------------------------------------------- vmagent reorder
def vmagent_reorder():
    a = Anim(24)
    a.static(text(16, 28, "One series, two vmagent queues", "b", size=18))
    QX, QW, GX, GW = 16, 120, 344, 120
    for i, y in enumerate((48, 110)):
        a.static(f'<rect x="{QX}" y="{y}" width="{QW}" height="44" rx="4" class="box"/>' + text(QX + QW / 2, y + 28, f"queue {i + 1}", "b", "middle"))
        a.static(f'<line x1="{QX + QW}" y1="{y + 22}" x2="{GX}" y2="{y + 22}" class="dash"/>')
    a.static(f'<rect x="{GX}" y="48" width="{GW}" height="106" rx="4" class="box"/>' + text(GX + GW / 2, 106, "gregoreo", "b", "middle"))
    # The stored series, full width.
    a.static(text(16, 192, 'stored: cpu{host="a"}', "m"))
    x0, x1 = 40, 440
    xs = {s: x0 + (x1 - x0) * (s - 10) / 30 for s in (10, 20, 30, 40)}
    a.static(f'<line x1="{x0 - 20}" y1="222" x2="{x1 + 20}" y2="222" class="ln"/>')
    for s, x in xs.items():
        a.static(text(x, 250, f"{s} s", "m", "middle"))

    def req(t, q, label):
        y = 48 + q * 62
        a.move(t, t + 1.2, 128, pill(QX + QW + 6, y - 4, label, "pk", 66), linger=0.2)

    def ans(t, q, code, cls):
        y = 48 + q * 62
        a.move(t, t + 1.0, -128, pill(GX - 60, y + 22, code, cls, 52), linger=0.4)

    req(0.5, 0, "@10 s"); ans(1.9, 0, "204", "pkok"); a.show(2.3, f'<circle cx="{xs[10]}" cy="222" r="7" class="dot"/>')
    req(3.0, 0, "@20 s"); ans(4.4, 0, "204", "pkok"); a.show(4.8, f'<circle cx="{xs[20]}" cy="222" r="7" class="dot"/>')
    caption(a, 290, 2.3, 5.4, "1. @10 s, @20 s: 204, written in order", "ok")
    req(5.4, 0, "@30 s"); req(5.4, 1, "@40 s")
    ans(6.8, 0, "503", "pkbad"); ans(6.8, 1, "503", "pkbad")
    caption(a, 316, 8.2, 10.0, "2. @30 s and @40 s: 503, both held", "")
    req(10.0, 1, "@40 s"); ans(11.4, 1, "204", "pkok")
    a.show(11.8, f'<circle cx="{xs[40]}" cy="222" r="7" class="dot"/>')
    caption(a, 342, 11.8, 13.6, "3. Queue 2 retries first: @40 s, 204", "ok")
    req(13.0, 0, "@30 s"); ans(14.4, 0, "400", "pkbad")
    x = xs[30]
    a.show(14.8, f'<circle cx="{x}" cy="222" r="7" class="hollow"/>'
                 f'<line x1="{x - 7}" y1="215" x2="{x + 7}" y2="229" class="xl"/><line x1="{x - 7}" y1="229" x2="{x + 7}" y2="215" class="xl"/>'
                 + text(x, 208, "30 s ≤ 40 s", "bad", "middle"))
    caption(a, 368, 14.8, 16.8, "4. Queue 1 retries @30 s: 400, out of order", "bad")
    caption(a, 394, 16.8, 18.8, ["5. vmagent skips the block and falls back", "from zstd to snappy for good"], "bad")
    caption(a, 456, 18.8, 21.4, ["With -remoteWrite.queues=1 the retries go", "one at a time: @30 s, then @40 s, both 204"], "m")
    a.write("vmagent-reorder", 500,
            "vmagent with two queues: @10 s and @20 s are written in order; @30 s and @40 s get 503 and are held; "
            "queue 2 retries first and @40 s gets 204; queue 1 retries @30 s, which gets 400 because 30 s is not "
            "after 40 s; vmagent skips the block and falls back from zstd to snappy; with one queue both arrive "
            "in order and get 204")


# ------------------------------------------------------------- HA leader
def ha_leader():
    a = Anim(24)
    a.static(text(16, 28, "One cluster, two replicas", "b", size=18))
    a.static(text(16, 50, "scrapes every 15 s, failover_timeout 30 s", "m"))
    X0, X1, S = 112, 460, 66  # time axis 0..66 s
    X = lambda s: X0 + (X1 - X0) * s / S
    rows = {"a": 108, "b": 158, "stored": 214}
    for name, y in rows.items():
        a.static(text(16, y + 6, name if name == "stored" else f"replica {name}", "b"))
        a.static(f'<line x1="{X0}" y1="{y}" x2="{X1}" y2="{y}" class="ln"/>')
    for s in (0, 15, 30, 45, 60):
        a.static(text(X(s), 252, f"{s} s", "m", "middle"))

    # The time cursor sweeps 0..66 s between T0 and T1; an event at s shows when it passes.
    T0, T1 = 0.5, 16.5
    at = lambda s: T0 + (T1 - T0) * s / S
    c = a._cls()
    a.css.append(f"@keyframes {c}{{0%,{a.pct(T0):.2f}%{{opacity:1;transform:translate(0px,0px)}}"
                 f"{a.pct(T1):.2f}%{{opacity:1;transform:translate({X1 - X0}px,0px)}}"
                 f"{a.pct(T1 + 0.3):.2f}%,100%{{opacity:0;transform:translate({X1 - X0}px,0px)}}}}"
                 f".{c}{{opacity:0;animation:{c} {a.period}s linear infinite}}")
    a.static(f'<g class="{c}"><line x1="{X0}" y1="84" x2="{X0}" y2="226" class="cur"/></g>')

    dot = lambda s, row, cls: f'<circle cx="{X(s):.1f}" cy="{rows[row]}" r="7" class="{cls}"/>'
    a.show(at(0), dot(0, "a", "dot") + dot(0, "stored", "dot"))
    caption(a, 290, at(0), at(3), "a@0: first sample, a is elected", "ok")
    a.show(at(15), dot(15, "a", "dot") + dot(15, "stored", "dot"))
    for s in (3, 18):
        a.show(at(s), dot(s, "b", "hollow"))
    caption(a, 316, at(3), at(19), "b@3, b@18: not the leader, dropped (204)", "m")
    a.show(at(20), text(X(20), 92, "a stops", "bad"))
    a.show(at(30), f'<line x1="{X(45):.1f}" y1="84" x2="{X(45):.1f}" y2="226" class="thr"/>'
                    + text(X(45) + 6, 80, "15 + 30 = 45", "bad"))
    a.show(at(33), dot(33, "b", "hollow"))
    caption(a, 342, at(20), at(48), "a stops; b@33: 33 is not after 45, dropped", "m")
    a.show(at(48), dot(48, "b", "dot") + dot(48, "stored", "dot"))
    caption(a, 368, at(48), at(63), "b@48: 48 > 45, b takes over (a → b)", "ok")
    a.show(at(63), dot(63, "b", "dot") + dot(63, "stored", "dot"))
    a.show(T1 + 0.5, f'<rect x="{X(15) + 8:.1f}" y="{rows["stored"] - 11}" width="{X(48) - X(15) - 16:.1f}" height="22" class="gap"/>'
                     + text((X(15) + X(48)) / 2, rows["stored"] + 6, "gap 33 s", "bad", "middle"))
    caption(a, 394, T1 + 0.5, T1 + 3.5, "gap 15 s to 48 s: over the 30 s timeout", "bad")
    caption(a, 430, T1 + 3.5, T1 + 6.0, ["A sample at exactly 45 s is still dropped;", "the leader change is in the sample's record."], "m")
    a.write("ha-leader", 472,
            "An HA pair scraping every 15 s, 3 s apart, failover_timeout 30 s: replica a is elected by its first "
            "sample at 0 s; b's samples at 3 s and 18 s are dropped and answered 204; a stops after 15 s; b at 33 s "
            "is dropped because 33 is not after 15 + 30 = 45; b at 48 s takes over, and the leader change is "
            "written in the same record as that sample; the stored series has a gap of 33 s, from 15 s to 48 s")


status_codes()
duplicate_resend()
vmagent_reorder()
ha_leader()
