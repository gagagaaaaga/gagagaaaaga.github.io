"""Building blocks for the walkthrough video.

A scene is one paragraph of narration. Every reveal is tied to a phrase in the
script, and words.json says when each word is spoken, so the picture follows the
voice. Scenes become HyperFrames compositions: HTML plus one paused GSAP timeline.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from PIL import ImageFont
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, Operator, String

HERE = Path(__file__).resolve().parent
WORDS = json.loads((HERE / "words.json").read_text(encoding="utf-8"))
INTER = str(HERE / "src/fonts/Inter-{}.otf")
esc = html.escape
BOLD, MONO, DASHED = ' font-weight="700"', ' class="mono"', ' stroke-dasharray="10 9"'

STAGE = {"bg": "#8c1c2b", "ink": "#fff4ee", "soft": "#f3c9c2", "line": "#d98a93", "box": "#741522", "go": "#ffb703"}
DARK = {"bg": "#14110f", "ink": "#f6efe9", "soft": "#b8aaa0", "line": "#6a5d55", "box": "#211c19", "go": "#ffb703"}


def norm(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def width(text: str, size: float, bold: bool = False, mono: bool = False) -> float:
    if mono:
        return len(text) * size * 0.6
    return ImageFont.truetype(INTER.format("Bold" if bold else "Regular"), 100).getlength(text) * size / 100


class Scene:
    def __init__(self, number: int, head: str, look: dict = STAGE) -> None:
        self.n, self.look = number, look
        self.words = [norm(w) for w in WORDS[number]["words"]]
        self.times = WORDS[number]["t"]
        self.dur = WORDS[number]["dur"]
        self.from_word = 0
        self.count = 0
        self.svg: list[str] = []
        self.html: list[str] = []
        self.tweens: list[str] = []
        self.head = head
        size = 54
        while width(head, size, True) > 1728:
            size -= 1
        self.html.append(f'<h2 id="s{number}-head" style="font-size:{size}px">{esc(head)}</h2>')

    def when(self, at) -> float:
        """Seconds into the scene when a phrase is spoken. Phrases must come in script order."""
        if at is None:
            return 0.0
        if isinstance(at, (int, float)):
            return float(at)
        want = [w for w in map(norm, at.split()) if w]
        for start in (self.from_word, 0):
            for i in range(start, len(self.words) - len(want) + 1):
                if self.words[i : i + len(want)] == want:
                    self.from_word = i
                    return max(0.0, self.times[i] - 0.12)
        raise SystemExit(f"scene {self.n}: not in the script: {at!r}")

    def new(self) -> str:
        self.count += 1
        return f"s{self.n}-e{self.count}"

    def show(self, ident: str, at, rise: int = 14) -> None:
        if at is None:
            return
        t = self.when(at)
        self.tweens.append(f'tl.fromTo("#{ident}",{{opacity:0,y:{rise}}},{{opacity:1,y:0,duration:.45,ease:"power3.out"}},B+{t:.2f});')

    def tween(self, ident: str, at, props: str, duration: float = 0.45) -> None:
        self.tweens.append(f'tl.to("#{ident}",{{{props},duration:{duration},ease:"power2.out"}},B+{self.when(at):.2f});')

    # ---- drawing ----
    def text(self, x, y, text, size=30, at=None, anchor="start", color="ink", bold=False, mono=False) -> str:
        i = self.new()
        fill = self.look.get(color, color)
        lines = text.split("\n")
        spans = "".join(f'<tspan x="{x}" dy="{0 if k == 0 else size * 1.3:.0f}">{esc(l)}</tspan>' for k, l in enumerate(lines))
        self.svg.append(
            f'<text id="{i}" x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"'
            f'{BOLD if bold else ""}{MONO if mono else ""}>{spans}</text>'
        )
        self.show(i, at)
        return i

    def box(self, x, y, w, h, title="", sub="", at=None, kind="box", size=34, mono=False, top=False) -> str:
        i = self.new()
        c = self.look
        fill, stroke, ink, soft, dash = c["box"], c["line"], c["ink"], c["soft"], ""
        if kind == "go":
            fill, stroke, ink, soft = c["go"], c["go"], "#2a1a00", "#2a1a00"
        if kind == "ghost":
            fill, dash = "none", ' stroke-dasharray="10 9"'
        if kind == "frame":
            fill = "none"
        while title and max(width(l, size, True, mono) for l in title.split("\n")) > w - 36:
            size -= 1
        subs = sub.split("\n") if sub else []
        ssize = min(27, size)
        while subs and max(width(l, ssize) for l in subs) > w - 36:
            ssize -= 1
        if ssize < 20:
            raise SystemExit(f"scene {self.n}: text too small in box {title!r}")
        titles = title.split("\n") if title else []
        tall = len(titles) * size * 1.2 + len(subs) * ssize * 1.32
        y0 = y + 48 if top else y + (h - tall) / 2 + size * 0.92
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2.5"{dash}/>']
        for k, l in enumerate(titles):
            out.append(f'<text x="{x + w / 2}" y="{y0 + k * size * 1.2:.0f}" font-size="{size}" font-weight="700" text-anchor="middle" fill="{ink}"{MONO if mono else ""}>{esc(l)}</text>')
        y1 = y0 + len(titles) * size * 1.2 - size * 0.92 + ssize * 1.1
        for k, l in enumerate(subs):
            out.append(f'<text x="{x + w / 2}" y="{y1 + k * ssize * 1.32:.0f}" font-size="{ssize}" text-anchor="middle" fill="{soft}">{esc(l)}</text>')
        self.svg.append(f'<g id="{i}">{"".join(out)}</g>')
        self.show(i, at)
        return i

    def arrow(self, points, at=None, label="", dash=False, color="soft", lx=None, ly=None, anchor="middle", both=False) -> str:
        """An arrow through the points, drawn on as it is named."""
        i = self.new()
        c = self.look.get(color, color)
        (x0, y0), (x1, y1) = points[-2], points[-1]
        n = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        ux, uy = (x1 - x0) / n, (y1 - y0) / n

        def tip(x, y, ux, uy):
            return f"{x:.0f},{y:.0f} {x - 20 * ux - 10 * uy:.0f},{y - 20 * uy + 10 * ux:.0f} {x - 20 * ux + 10 * uy:.0f},{y - 20 * uy - 10 * ux:.0f}"

        d = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in [*points[:-1], (x1 - 14 * ux, y1 - 14 * uy)])
        if dash or at is None:
            self.svg.append(
                f'<g id="{i}"><path d="{d}" fill="none" stroke="{c}" stroke-width="3.5"{DASHED if dash else ""}/>'
                f'<polygon points="{tip(x1, y1, ux, uy)}" fill="{c}"/></g>'
            )
            self.show(i, at, 0)
        else:
            t = self.when(at)
            self.svg.append(
                f'<path id="{i}" class="draw" d="{d}" pathLength="100" fill="none" stroke="{c}" stroke-width="3.5"/>'
                f'<polygon id="{i}t" points="{tip(x1, y1, ux, uy)}" fill="{c}" opacity="0"/>'
            )
            self.tweens.append(f'tl.to("#{i}",{{strokeDashoffset:0,autoRound:false,duration:.5,ease:"power2.inOut"}},B+{t:.2f});')
            self.tweens.append(f'tl.to("#{i}t",{{opacity:1,duration:.15}},B+{t + 0.42:.2f});')
        if label:
            mx = lx if lx is not None else (points[0][0] + points[-1][0]) / 2
            my = ly if ly is not None else (points[0][1] + points[-1][1]) / 2 - 18
            self.text(mx, my, label, 26, at, anchor, "soft")
        return i

    def raw(self, svg: str, at=None, rise: int = 0) -> str:
        i = self.new()
        self.svg.append(f'<g id="{i}">{svg}</g>')
        self.show(i, at, rise)
        return i

    def dim(self, ident: str, at, to: float = 0.3) -> None:
        self.tween(ident, at, f"opacity:{to}")

    def ring(self, x, y, w, h, at, until=None) -> None:
        """Point at something already on screen."""
        i = self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="none" stroke="#ffb703" stroke-width="6"/>', at)
        if until:
            self.tween(i, until, "opacity:0")

    def cross(self, x, y, w, h, at) -> None:
        self.raw(f'<path d="M{x} {y + h} L{x + w} {y}" stroke="#ffb703" stroke-width="7" stroke-linecap="round"/>', at)

    def body(self) -> str:
        art = f'<svg viewBox="0 0 1920 1080" width="1920" height="1080">{"".join(self.svg)}</svg>' if self.svg else ""
        return "".join(self.html) + art


MAX_COLUMNS = 108
COLORS = [
    (Comment, "#a3968c"), (String, "#ecc98a"), (Number, "#f3c9c2"), (Keyword, "#ff9d8f"),
    (Name.Function, "#ffffff"), (Name.Class, "#ffffff"), (Name.Decorator, "#c9a7e0"), (Name.Builtin, "#a9cfe8"), (Operator.Word, "#ff9d8f"),
]


def find(path: str, start: str, count: int = 1, after: str = "") -> tuple[int, int]:
    """Line numbers (first, last) of `count` lines starting at the first line that contains `start`."""
    lines = (HERE / "src" / path).read_text(encoding="utf-8").split("\n")
    begin = next((k for k, l in enumerate(lines) if after in l), None) if after else 0
    if begin is None:
        raise SystemExit(f"{path}: no line has {after!r}")
    for k in range(begin, len(lines)):
        if start in lines[k]:
            return k + 1, k + count
    raise SystemExit(f"{path}: no line has {start!r}")


def code(number: int, head: str, path: str, parts, cues, lang: str = "python", label: str = "", columns: int = MAX_COLUMNS) -> Scene:
    """Real source lines, with their real line numbers. Each cue lights some lines and explains them."""
    s = Scene(number, head, DARK)
    source = "\n".join(l if len(l) <= columns else l[:columns] + " …" for l in (HERE / "src" / path).read_text(encoding="utf-8").split("\n"))
    by_line: list[list[tuple[str, str]]] = [[]]
    for kind, value in lex(source, get_lexer_by_name(lang, stripnl=False, ensurenl=False)):
        color = next((c for k, c in COLORS if kind in k), "#efe6df")
        for k, piece in enumerate(value.split("\n")):
            if k:
                by_line.append([])
            if piece:
                by_line[-1].append((piece, color))
    rows: list[int | None] = []
    for first, last in parts:
        if rows:
            rows.append(None)
        rows += range(first, last + 1)
    plain = {r: "".join(p for p, _ in by_line[r - 1]) for r in rows if r}
    cut = min(len(t) - len(t.lstrip()) for t in plain.values() if t.strip())
    longest = max(len(t) - cut for t in plain.values())
    size = min(33, 1620 / (longest * 0.6), 660 / (len(rows) * 1.5))
    if size < 21:
        raise SystemExit(f"scene {number}: code would be {size:.0f}px ({len(rows)} rows, {longest} columns)")
    out = []
    for k, r in enumerate(rows):
        if r is None:
            out.append(f'<div class="row gap" id="s{number}-r{k}"><i></i><b></b><span>⋯</span></div>')
            continue
        left, cells = cut, []
        for piece, color in by_line[r - 1]:
            drop = min(left, len(piece)) if left and not piece[:left].strip() else 0
            left -= drop
            if piece[drop:]:
                cells.append(f'<span style="color:{color}">{esc(piece[drop:])}</span>')
        out.append(f'<div class="row" id="s{number}-r{k}"><i id="s{number}-m{k}"></i><b>{r}</b><span>{"".join(cells)}</span></div>')
    s.html.append(f'<p class="file" id="s{number}-file">{esc(label or "my-voice/app/" + path)}</p>')
    s.html.append(f'<div class="code" id="s{number}-code" style="font-size:{size:.1f}px">{"".join(out)}</div>')
    lit: set[int] | None = None
    note = None
    for c, (phrase, targets, explain) in enumerate(cues):
        t = s.when(phrase)
        now = set()
        for target in targets if isinstance(targets, list) else [targets]:
            target, extra = target if isinstance(target, tuple) else (target, 1)
            hits = [k for k, r in enumerate(rows) if r and target in plain[r]]
            if not hits:
                raise SystemExit(f"scene {number}: no shown line has {target!r}")
            now |= set(range(hits[0], hits[0] + extra))
        everything = set(range(len(rows)))
        for ids, opacity in ((now if lit is not None else set(), 1), (everything - now if lit is None else lit - now, 0.5)):
            if ids:
                sel = ",".join(f"#s{number}-r{k}" for k in sorted(ids))
                s.tweens.append(f'tl.to("{sel}",{{opacity:{opacity},duration:.35}},B+{t:.2f});')
        for ids, opacity in ((now - (lit or set()), 1), ((lit or set()) - now, 0)):
            ids = [k for k in ids if rows[k]]
            if ids:
                sel = ",".join(f"#s{number}-m{k}" for k in sorted(ids))
                s.tweens.append(f'tl.to("{sel}",{{opacity:{opacity},duration:.35}},B+{t:.2f});')
        lit = now
        if explain:
            if width(explain, 36) > 1728:
                raise SystemExit(f"scene {number}: note too long: {explain}")
            if note:
                s.tweens.append(f'tl.to("#{note}",{{opacity:0,duration:.15}},B+{max(0, t - 0.15):.2f});')
            note = f"s{number}-n{c}"
            s.html.append(f'<p class="note" id="{note}">{esc(explain)}</p>')
            s.show(note, t, 10)
    return s


CSS = """
@font-face{font-family:"Inter V";src:url("assets/fonts/inter.woff2");font-weight:100 900}
@font-face{font-family:"JB Mono";src:url("assets/fonts/jbmono.woff2");font-weight:100 800}
#root{position:absolute;inset:0;font-family:"Inter V",sans-serif;background:#14110f;overflow:hidden}
.scene{position:absolute;inset:0;color:#fff4ee}
.scene h2{position:absolute;left:96px;top:72px;margin:0;font-weight:700;line-height:1.15;letter-spacing:-.015em;white-space:nowrap}
.scene svg{position:absolute;inset:0;font-family:"Inter V",sans-serif}
.scene .mono,.code,.file{font-family:"JB Mono",monospace}
.draw{stroke-dasharray:100 120;stroke-dashoffset:110}
.file{position:absolute;left:96px;top:148px;margin:0;font-size:26px;color:#b8aaa0}
.code{position:absolute;left:84px;top:214px;width:1752px;line-height:1.5;font-variant-ligatures:none}
.row{position:relative;white-space:pre;height:1.5em;padding-left:22px}
.row i{position:absolute;left:0;top:0;bottom:0;width:7px;background:#ffb703;opacity:0}
.row b{display:inline-block;width:3.2em;font-weight:400;color:#a3968c;text-align:right;margin-right:1.3em;font-size:.8em}
.row.gap{color:#a3968c}
.note{position:absolute;left:96px;top:926px;margin:0;font-size:36px;line-height:1.3;color:#ffcf57;white-space:nowrap;opacity:0}
.card{position:absolute;inset:0;background:#8c1c2b;color:#fff4ee}
.card h1{position:absolute;left:96px;top:400px;margin:0;font-size:112px;line-height:1.08;font-weight:700;letter-spacing:-.025em;max-width:1700px;text-wrap:balance}
.card canvas,.card svg{position:absolute;left:0;top:0}
.shot{position:absolute;border-radius:14px;border:2px solid #d98a93}
"""
