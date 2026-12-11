"""手绘风格 SVG 小工具：沿用 docs/images 的配色约定（橙色＝调用大模型，靛蓝＝核心），自动检查文字是否溢出"""

from html import escape

FONT = "'PingFang SC','Microsoft YaHei','Noto Sans CJK SC','Noto Sans SC',-apple-system,'Segoe UI',sans-serif"
KINDS = {
    "plain": ("#f8fafc", "#cbd5e1", "#0f172a", "#475569"),
    "core": ("#eef2ff", "#a5b4fc", "#3730a3", "#4338ca"),
    "llm": ("#fffbeb", "#fcd34d", "#78350f", "#92400e"),
    "green": ("#f0fdf4", "#86efac", "#14532d", "#166534"),
    "red": ("#fef2f2", "#fca5a5", "#7f1d1d", "#991b1b"),
    "muted": ("#f1f5f9", "#e2e8f0", "#64748b", "#94a3b8"),
    "white": ("#ffffff", "#cbd5e1", "#0f172a", "#475569"),
}
COLORS = {
    "grey": ("#94a3b8", "ar"),
    "indigo": ("#6366f1", "arA"),
    "amber": ("#f59e0b", "arO"),
    "green": ("#22c55e", "arG"),
    "red": ("#ef4444", "arR"),
}
WARN: list[str] = []


def tw(s: str, size: float) -> float:
    """估算文字宽度：中日韩字符按 1 个字号，其余按 0.58 个字号"""
    return sum(size if ord(ch) > 0x2E80 else size * 0.58 for ch in s)


class Svg:
    """一张图：累积 SVG 片段，最后 render 成完整文件"""

    def __init__(self, name, w, h):
        self.name, self.w, self.h, self.parts = name, w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(
        self,
        x,
        y,
        s,
        size=13,
        fill="#334155",
        anchor="start",
        weight=None,
        maxw=None,
        italic=False,
    ):
        if maxw is not None and tw(s, size) > maxw:
            WARN.append(
                f"{self.name}: 文字可能溢出（{tw(s, size):.0f}>{maxw:.0f}）：{s}"
            )
        w = f' font-weight="{weight}"' if weight else ""
        it = ' font-style="italic"' if italic else ""
        self.add(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{w}{it}>{escape(s)}</text>'
        )

    def box(
        self,
        x,
        y,
        w,
        h,
        title,
        subs=(),
        kind="plain",
        llm=False,
        tsize=15,
        ssize=12,
        center=False,
        shadow=True,
        rx=10,
        gap=19,
        dash=False,
    ):
        fill, stroke, tc, sc = KINDS[kind]
        sh = ' filter="url(#sh)"' if shadow else ""
        d = ' stroke-dasharray="5 4"' if dash else ""
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{sh}{d}/>'
        )
        n = 1 + len(subs)
        block = tsize + (n - 1) * gap
        ty = y + (h - block) / 2 + tsize * 0.85
        tx, anc = (x + w / 2, "middle") if center else (x + 14, "start")
        maxw = w - 28 - (12 if llm and not center else 0)
        self.text(tx, ty, title, tsize, tc, anc, "700", maxw)
        for i, s in enumerate(subs):
            self.text(
                tx,
                ty + gap * (i + 1) - (tsize - ssize) * 0.3,
                s,
                ssize,
                sc,
                anc,
                None,
                w - 24,
            )
        if llm:
            self.dot(x + w - 13, y + 13)

    def pill(self, x, y, w, h, label, kind="muted", size=13):
        fill, stroke, tc, _ = KINDS[kind]
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{stroke}"/>'
        )
        self.text(
            x + w / 2, y + h / 2 + size * 0.35, label, size, tc, "middle", None, w - 12
        )

    def dot(self, x, y, r=5):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#f59e0b"/>')

    def line(self, pts, color="grey", dashed=False, arrow=True, width=1.6):
        c, m = COLORS[color]
        d = "M" + " L".join(f"{a},{b}" for a, b in pts)
        da = ' stroke-dasharray="5 4"' if dashed else ""
        me = f' marker-end="url(#{m})"' if arrow else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{width}"{da}{me}/>'
        )

    def curve(self, d, color="grey", dashed=False, arrow=True, width=1.6):
        c, m = COLORS[color]
        da = ' stroke-dasharray="5 4"' if dashed else ""
        me = f' marker-end="url(#{m})"' if arrow else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{width}"{da}{me}/>'
        )

    def label(self, x, y, s, size=12, fill="#64748b", anchor="middle", bg=True):
        if bg:
            w = tw(s, size) + 10
            x0 = (
                x - w / 2
                if anchor == "middle"
                else (x - 5 if anchor == "start" else x - w + 5)
            )
            self.add(
                f'<rect x="{x0:.1f}" y="{y - size - 1}" width="{w:.1f}" height="{size + 7}" rx="4" fill="#ffffff"/>'
            )
        self.text(x, y, s, size, fill, anchor)

    def frame(
        self,
        x,
        y,
        w,
        h,
        title=None,
        sub=None,
        fill="#f8fafc",
        stroke="#e2e8f0",
        rx=16,
        dash=False,
    ):
        d = ' stroke-dasharray="6 5"' if dash else ""
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"{d}/>'
        )
        if title:
            self.text(x + 20, y + 28, title, 15, "#0f172a", "start", "700")
            if sub:
                self.text(x + 28 + tw(title, 15), y + 28, sub, 12, "#94a3b8")

    def render(self, aria):
        markers = "".join(
            f'<marker id="{m}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for c, m in COLORS.values()
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
            f'font-family="{FONT}" role="img" aria-label="{escape(aria)}">\n'
            f'  <defs>{markers}<filter id="sh" x="-10%" y="-10%" width="120%" height="140%">'
            f'<feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0f172a" flood-opacity="0.08"/></filter></defs>\n'
            f'  <rect width="{self.w}" height="{self.h}" rx="16" fill="#ffffff"/>\n  '
            + "\n  ".join(self.parts)
            + "\n</svg>\n"
        )
