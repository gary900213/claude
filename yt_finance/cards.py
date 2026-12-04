"""畫面中間的圖卡：走勢圖、行情表、大數字卡、重點卡。台灣習慣：紅漲綠跌。"""
from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image, ImageDraw

from yt_finance.data import Series
from yt_finance.render import _fp, bold_font, font, wrap

UP = (214, 48, 49)
DOWN = (24, 140, 74)
FLAT = (90, 90, 100)
INK = (40, 40, 52)
MUTED = (110, 112, 125)

_mpl_ready = False


def _mpl_font() -> None:
    global _mpl_ready
    if not _mpl_ready:
        font_manager.fontManager.addfont(_fp())
        name = font_manager.FontProperties(fname=_fp()).get_name()
        plt.rcParams.update({"font.family": [name, "DejaVu Sans"], "axes.unicode_minus": False})
        _mpl_ready = True


def color_of(x: float) -> tuple[int, int, int]:
    return UP if x > 0.005 else DOWN if x < -0.005 else FLAT


def hexc(c) -> str:
    return "#%02x%02x%02x" % c


def fmt(v: float, digits: int) -> str:
    return f"{v:,.{digits}f}"


def pct(x: float) -> str:
    return f"{'▲' if x > 0 else '▼' if x < 0 else ''}{abs(x):.2f}%"


def line_chart(s: Series, size: tuple[int, int], days: int = 66, title: str | None = None) -> Image.Image:
    """近三個月走勢＋20 / 60 日均線。"""
    _mpl_font()
    w, h = size
    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    closes = s.closes
    ma = lambda n: [sum(closes[max(0, i - n + 1): i + 1]) / len(closes[max(0, i - n + 1): i + 1]) for i in range(len(closes))]
    x = list(range(len(closes)))[-days:]
    ax.plot(x, closes[-days:], color="#1f3a68", lw=4, label="收盤")
    ax.plot(x, ma(20)[-days:], color="#f2994a", lw=2.5, ls="--", label="20 日均線")
    ax.plot(x, ma(60)[-days:], color="#9b51e0", lw=2.5, ls=":", label="60 日均線")
    ax.fill_between(x, closes[-days:], min(closes[-days:]) * 0.995, color="#1f3a68", alpha=0.06)
    c = color_of(s.change())
    ax.scatter([x[-1]], [closes[-1]], s=160, color=hexc(c), zorder=5)
    ax.annotate(fmt(s.last, s.digits), (x[-1], closes[-1]), xytext=(-12, 18), textcoords="offset points",
                ha="right", fontsize=26, color=hexc(c), weight="bold")
    ticks = x[:: max(1, len(x) // 5)]
    ax.set_xticks(ticks, [s.dates[i].strftime("%m/%d") for i in ticks], fontsize=18, color="#555")
    ax.tick_params(axis="y", labelsize=18, colors="#555")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="best", fontsize=17, framealpha=0.8, ncol=3)
    ax.set_title(title or f"{s.name}　近三個月", fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True)
    plt.close(fig)
    img = Image.open(buf).convert("RGBA")
    idx = list(range(len(x)))
    img.anim = {"type": "line", "w": w, "h": h, "title": title or f"{s.name}　近三個月", "yfmt": "num", "zero": False, "draw": 2.6,
                "xticks": [[i, s.dates[x[i]].strftime("%m/%d")] for i in idx[:: max(1, len(idx) // 5)]],
                "series": [{"name": "收盤", "color": "#1f3a68", "values": closes[-days:], "fill": True},
                           {"name": "20 日均線", "color": "#f2994a", "values": ma(20)[-days:], "dash": True},
                           {"name": "60 日均線", "color": "#9b51e0", "values": ma(60)[-days:], "dash": True}]}
    return img


def _canvas(size) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def table_card(title: str, rows: list[tuple[str, str, float | None, str]], size: tuple[int, int]) -> Image.Image:
    """rows: (名稱, 數值字串, 漲跌幅 %, 備註)。"""
    w, h = size
    img, d = _canvas(size)
    tf = bold_font(int(min(w, h * 1.6) * 0.045))
    d.text((20, 10), title, font=tf, fill=INK)
    top = 20 + tf.size * 1.6
    rh = min((h - top - 10) / max(len(rows), 1), 110)
    f = font(int(rh * 0.56))
    fb = bold_font(int(rh * 0.56))
    for i, (name, val, chg, note) in enumerate(rows):
        y = top + i * rh
        if i % 2 == 0:
            d.rounded_rectangle((10, y, w - 10, y + rh - 6), 14, fill=(236, 233, 226, 255))
        cy = y + (rh - 6 - f.size) / 2 - 4
        d.text((30, cy), name, font=f, fill=INK)
        d.text((w * 0.52 - fb.getlength(val), cy), val, font=fb, fill=INK)
        if chg is not None:
            t = pct(chg)
            d.text((w * 0.78 - fb.getlength(t), cy), t, font=fb, fill=color_of(chg))
        if note:
            nf = font(int(rh * 0.42))
            d.text((w * 0.82, cy + 4), note, font=nf, fill=MUTED)
    img.anim = {"type": "grid", "w": w, "h": h, "title": title, "header": None,
                "rows": [[{"t": n}, {"t": v}] + ([{"t": pct(c), "c": hexc(color_of(c))}] if c is not None else [{"t": ""}]) + [{"t": nt, "c": "#7a7d8a"}]
                         for n, v, c, nt in rows]}
    return img


def big_card(title: str, big: str, sub: str, color=INK, size=(1300, 640), extra: list[str] | None = None) -> Image.Image:
    w, h = size
    img, d = _canvas(size)
    tf = bold_font(int(min(w, h * 1.6) * 0.055))
    d.text(((w - tf.getlength(title)) / 2, h * 0.08), title, font=tf, fill=INK)
    bs = int(min(w, h * 1.6) * 0.16)
    bf = bold_font(bs)
    while bf.getlength(big) > w * 0.92:
        bs -= 6
        bf = bold_font(bs)
    d.text(((w - bf.getlength(big)) / 2, h * 0.28), big, font=bf, fill=color)
    sf = font(int(min(w, h * 1.6) * 0.045))
    y = h * 0.28 + bs * 1.35
    for ln in [sub] + (extra or []):
        for part in wrap(ln, sf, int(w * 0.9)):
            d.text(((w - sf.getlength(part)) / 2, y), part, font=sf, fill=MUTED)
            y += sf.size * 1.4
    img.anim = {"type": "big", "w": w, "h": h, "title": title, "big": big, "color": hexc(color) if isinstance(color, tuple) else color,
                "lines": [sub] + (extra or [])}
    return img


def point_card(title: str, points: list[str], size=(1300, 640), emoji: str = "") -> Image.Image:
    """重點卡：大標題＋條列，整體垂直置中。"""
    w, h = size
    tall = h > w * 0.8
    tf = bold_font(int(w * (0.085 if tall else 0.05)))
    pf = font(int(w * (0.06 if tall else 0.036)))
    tlines = wrap(title, tf, int(w * 0.9))
    plines = [wrap(p, pf, int(w * 0.8)) for p in points]
    content_h = len(tlines) * tf.size * 1.3 + tf.size * 0.8 + sum(len(pl) * pf.size * 1.45 + pf.size * 0.6 for pl in plines)
    img, d = _canvas(size)
    y = max(h * 0.05, (h - content_h) / 2)
    for ln in tlines:
        d.text(((w - tf.getlength(ln)) / 2, y), ln, font=tf, fill=(31, 58, 104))
        y += tf.size * 1.3
    d.line((w * 0.3, y + tf.size * 0.25, w * 0.7, y + tf.size * 0.25), fill=(242, 153, 74), width=5)
    y += tf.size * 0.8
    for parts in plines:
        r = pf.size * 0.22
        cx, cy = w * 0.08, y + pf.size * 0.62
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(242, 153, 74))
        for part in parts:
            d.text((w * 0.08 + pf.size * 0.7, y), part, font=pf, fill=INK)
            y += pf.size * 1.45
        y += pf.size * 0.6
    img.anim = {"type": "points", "w": w, "h": h, "title": title, "points": points, "tall": tall}
    return img


def history_chart(points: list[tuple[str, float]], title: str, size: tuple[int, int], target: float | None = None,
                  unit: str = "%") -> Image.Image:
    _mpl_font()
    w, h = size
    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    labels = [p[0] for p in points]
    vals = [p[1] for p in points]
    ax.bar(range(len(vals)), vals, color=["#d63031" if v > (target or 0) else "#1f3a68" for v in vals], alpha=0.85)
    if target is not None:
        ax.axhline(target, color="#f2994a", ls="--", lw=3)
        ax.text(0, target, f" 目標 {target}{unit}", color="#f2994a", fontsize=20, va="bottom")
    step = max(1, len(labels) // 6)
    ax.set_xticks(range(0, len(labels), step), labels[::step], fontsize=17, color="#555")
    ax.tick_params(axis="y", labelsize=18, colors="#555")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.set_title(title, fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True)
    plt.close(fig)
    img = Image.open(buf).convert("RGBA")
    img.anim = {"type": "bars", "w": w, "h": h, "title": title, "values": vals, "labels": labels,
                "colors": ["#d63031" if v > (target or 0) else "#1f3a68" for v in vals],
                "ref": target, "refLabel": f"目標 {target}{unit}" if target is not None else "", "lastLabel": f"{vals[-1]:.1f}{unit}"}
    return img


def _fig(size):
    _mpl_font()
    w, h = size
    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    return fig, ax


def _png(fig) -> Image.Image:
    note = getattr(fig, "_note", "")
    fig.tight_layout(rect=(0, 0.05, 1, 1) if note else None)
    if note:
        fig.text(0.01, 0.012, note, fontsize=14, color="#777")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True)
    plt.close(fig)
    return Image.open(buf).convert("RGBA")


def bar_series(bars: list[tuple[str, float]], title: str, size, unit: str = "") -> Image.Image:
    """直條圖（例如成交金額），最後一根標出數值，虛線是平均。"""
    fig, ax = _fig(size)
    vals = [v for _, v in bars]
    avg = sum(vals[:-1]) / max(len(vals) - 1, 1)
    colors = ["#b8c4d9"] * (len(vals) - 1) + ["#d63031" if vals[-1] >= avg else "#1f3a68"]
    ax.bar(range(len(vals)), vals, color=colors)
    ax.axhline(avg, color="#f2994a", ls="--", lw=3)
    ax.text(0, avg, f" 平均 {avg:,.0f}{unit}", color="#f2994a", fontsize=20, va="bottom", weight="bold")
    ax.annotate(f"{vals[-1]:,.0f}{unit}", (len(vals) - 1, vals[-1]), xytext=(0, 8), textcoords="offset points",
                ha="center", fontsize=22, weight="bold", color=colors[-1])
    step = max(1, len(bars) // 6)
    ax.set_xticks(range(0, len(bars), step), [b[0] for b in bars][::step], fontsize=17, color="#555")
    ax.tick_params(axis="y", labelsize=17, colors="#555")
    ax.grid(axis="y", alpha=0.25)
    ax.set_title(title, fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    img = _png(fig)
    img.anim = {"type": "bars", "w": size[0], "h": size[1], "title": title, "values": vals, "labels": [b[0] for b in bars],
                "colors": colors, "ref": avg, "refLabel": f"平均 {avg:,.0f}{unit}", "lastLabel": f"{vals[-1]:,.0f}{unit}"}
    return img


def hbar(items: list[tuple[str, float]], title: str, size) -> Image.Image:
    """橫條圖（例如類股漲跌幅），紅漲綠跌。"""
    fig, ax = _fig(size)
    items = list(reversed(items))
    vals = [v for _, v in items]
    ax.barh(range(len(items)), vals, color=["#d63031" if v > 0 else "#18a058" for v in vals], height=0.65)
    ax.set_yticks(range(len(items)), [n for n, _ in items], fontsize=21, color="#333")
    ax.axvline(0, color="#888", lw=1.5)
    span = max(abs(v) for v in vals) or 1
    for i, v in enumerate(vals):
        ax.text(v + (span * 0.02 if v >= 0 else -span * 0.02), i, f"{v:+.2f}%", va="center",
                ha="left" if v >= 0 else "right", fontsize=19, weight="bold", color="#d63031" if v > 0 else "#18a058")
    ax.set_xlim(-span * 1.35, span * 1.35)
    ax.tick_params(axis="x", labelsize=16, colors="#777")
    ax.grid(axis="x", alpha=0.2)
    ax.set_title(title, fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    img = _png(fig)
    img.anim = {"type": "hbar", "w": size[0], "h": size[1], "title": title, "items": [[n, v] for n, v in reversed(items)]}
    return img


def grid_card(title: str, header: list[str], rows: list[list], size, note: str = "") -> Image.Image:
    """自動調整欄寬的表格。cell 可以是字串，或 (字串, 顏色)。"""
    w, h = size
    img, d = _canvas(size)
    tf = bold_font(int(min(w, h * 1.6) * 0.045))
    d.text((20, 10), title, font=tf, fill=INK)
    top = 20 + tf.size * 1.7
    n = len(rows) + 1
    rh = min((h - top - (40 if note else 10)) / n, 110)
    txt = lambda c: c[0] if isinstance(c, tuple) else str(c)
    size_px = int(rh * 0.52)
    while size_px > 14:
        f, fb = font(size_px), bold_font(size_px)
        widths = [max(fb.getlength(txt(r[i])) for r in [header] + rows) for i in range(len(header))]
        if sum(widths) + 50 * len(header) <= w - 40:
            break
        size_px -= 2
    gap = (w - 40 - sum(widths)) / len(header)
    xs, x = [], 20 + gap / 2
    for cw in widths:
        xs.append(x)
        x += cw + gap
    for r_i, row in enumerate([header] + rows):
        y = top + r_i * rh
        if r_i == 0:
            d.rounded_rectangle((10, y, w - 10, y + rh - 6), 14, fill=(31, 58, 104, 255))
        elif r_i % 2 == 0:
            d.rounded_rectangle((10, y, w - 10, y + rh - 6), 14, fill=(236, 233, 226, 255))
        for c_i, cell in enumerate(row):
            t = txt(cell)
            color = (255, 255, 255) if r_i == 0 else (cell[1] if isinstance(cell, tuple) else INK)
            ft = fb if (r_i == 0 or c_i == 0) else f
            cx = xs[c_i] + (widths[c_i] - ft.getlength(t)) / 2 if c_i else xs[c_i]
            d.text((cx, y + (rh - 6 - ft.size) / 2 - 4), t, font=ft, fill=color)
    if note:
        nf = font(max(16, int(rh * 0.3)))
        d.text((20, h - nf.size - 8), note, font=nf, fill=MUTED)
    cell = lambda c: {"t": c[0], "c": hexc(c[1])} if isinstance(c, tuple) else {"t": str(c)}
    img.anim = {"type": "grid", "w": w, "h": h, "title": title, "header": header, "rows": [[cell(c) for c in r] for r in rows], "note": note}
    return img
