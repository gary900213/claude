"""財經頻道三位原創角色：多多牛（看多）、空空熊（看空）、龜爺（長期投資的老前輩）。

每個角色兩張圖：閉嘴（idle）與張嘴（talk），影片裡交替做出說話動畫。
用 Playwright（Chromium）把 SVG 轉成透明背景 PNG，PNG 會 commit 進 repo。

    python -m yt_finance.characters.draw
"""
from __future__ import annotations

import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
INK = "#4a3530"
S = f'stroke="{INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
BLUSH = "#ff9e9a"


def grad(gid: str, c1: str, c2: str) -> str:
    return (
        f'<radialGradient id="{gid}" cx="45%" cy="35%" r="75%">'
        f'<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/></radialGradient>'
    )


def eyes(y: int, dx: int = 42, r: tuple[int, int] = (12, 15)) -> str:
    out = ""
    for x in (200 - dx, 200 + dx):
        out += f'<ellipse cx="{x}" cy="{y}" rx="{r[0]}" ry="{r[1]}" fill="{INK}"/>'
        out += f'<circle cx="{x - 4}" cy="{y - 5}" r="4.5" fill="#fff"/>'
    return out


def blush(y: int, dx: int = 72) -> str:
    return "".join(
        f'<ellipse cx="{x}" cy="{y}" rx="20" ry="10" fill="{BLUSH}" opacity="0.7"/>' for x in (200 - dx, 200 + dx)
    )


def mouth(y: int, talk: bool, w: int = 13) -> str:
    if talk:
        return (
            f'<path d="M{200 - w} {y - 3} Q200 {y + 26} {200 + w} {y - 3} Z" fill="#8a3b36" {S} stroke-width="5"/>'
            f'<ellipse cx="200" cy="{y + 10}" rx="{w * 0.5:.0f}" ry="4" fill="#ff8f8f"/>'
        )
    return f'<path d="M{200 - w} {y} Q200 {y + 12} {200 + w} {y}" fill="none" {S} stroke-width="5"/>'


def shadow() -> str:
    return '<ellipse cx="200" cy="378" rx="120" ry="12" fill="#000" opacity="0.12"/>'


# ------------------------------------------------------------------ 多多牛
def bull(talk: bool) -> str:
    body = "#f29b72"
    return f"""
<defs>{grad("bb", "#ffc4a3", body)}</defs>
{shadow()}
<ellipse cx="155" cy="365" rx="30" ry="15" fill="#d9784f" {S}/>
<ellipse cx="245" cy="365" rx="30" ry="15" fill="#d9784f" {S}/>
<path d="M132 168 C 92 160, 72 128, 80 88 C 100 116, 120 130, 150 140 Z" fill="#fff1d2" {S}/>
<path d="M268 168 C 308 160, 328 128, 320 88 C 300 116, 280 130, 250 140 Z" fill="#fff1d2" {S}/>
<ellipse cx="88" cy="200" rx="30" ry="15" fill="{body}" {S} transform="rotate(-25 88 200)"/>
<ellipse cx="312" cy="200" rx="30" ry="15" fill="{body}" {S} transform="rotate(25 312 200)"/>
<path d="M72 262 C 72 172, 128 132, 200 132 C 272 132, 328 172, 328 262
         C 328 330, 278 360, 200 360 C 122 360, 72 330, 72 262 Z" fill="url(#bb)" {S}/>
<path d="M182 138 Q186 112 202 122 Q210 104 222 136" fill="{body}" {S} stroke-width="6"/>
<ellipse cx="150" cy="172" rx="30" ry="13" fill="#fff" opacity="0.6" transform="rotate(-20 150 172)"/>
{eyes(222)}
{blush(250, 88)}
<ellipse cx="200" cy="284" rx="56" ry="38" fill="#ffd9bf" {S}/>
<ellipse cx="180" cy="274" rx="6" ry="8" fill="{INK}"/>
<ellipse cx="220" cy="274" rx="6" ry="8" fill="{INK}"/>
<path d="M181 279 Q200 302 219 279" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>
<path d="M181 279 Q200 302 219 279" fill="none" stroke="#f5c542" stroke-width="5" stroke-linecap="round"/>
{mouth(306, talk, 14)}
<ellipse cx="80" cy="300" rx="18" ry="26" fill="{body}" {S} transform="rotate(20 80 300)"/>
<ellipse cx="330" cy="230" rx="18" ry="26" fill="{body}" {S} transform="rotate(-30 330 230)"/>
<path d="M352 182 l12 -20 l12 20 z" fill="#e8453c" {S} stroke-width="4"/>
<rect x="358" y="180" width="12" height="22" fill="#e8453c" {S} stroke-width="4"/>
"""


# ------------------------------------------------------------------ 空空熊
def bear(talk: bool) -> str:
    body = "#7fb79c"
    return f"""
<defs>{grad("rb", "#c3e6d2", body)}</defs>
{shadow()}
<ellipse cx="155" cy="365" rx="30" ry="15" fill="#5f9a7e" {S}/>
<ellipse cx="245" cy="365" rx="30" ry="15" fill="#5f9a7e" {S}/>
<circle cx="112" cy="150" r="34" fill="{body}" {S}/>
<circle cx="288" cy="150" r="34" fill="{body}" {S}/>
<circle cx="112" cy="150" r="16" fill="#cfe9da"/>
<circle cx="288" cy="150" r="16" fill="#cfe9da"/>
<path d="M72 262 C 72 172, 128 132, 200 132 C 272 132, 328 172, 328 262
         C 328 330, 278 360, 200 360 C 122 360, 72 330, 72 262 Z" fill="url(#rb)" {S}/>
<ellipse cx="150" cy="172" rx="30" ry="13" fill="#fff" opacity="0.55" transform="rotate(-20 150 172)"/>
<path d="M136 190 L172 182" fill="none" {S} stroke-width="6"/>
<path d="M228 182 L264 190" fill="none" {S} stroke-width="6"/>
{eyes(226, 42, (10, 12))}
<circle cx="158" cy="226" r="29" fill="#ffffff" fill-opacity="0.18" {S} stroke-width="5"/>
<circle cx="242" cy="226" r="29" fill="#ffffff" fill-opacity="0.18" {S} stroke-width="5"/>
<path d="M187 224 Q200 216 213 224" fill="none" {S} stroke-width="5"/>
{blush(262, 90)}
<ellipse cx="200" cy="288" rx="50" ry="34" fill="#f5ecdc" {S}/>
<ellipse cx="200" cy="272" rx="14" ry="9" fill="{INK}"/>
{mouth(300, talk, 12)}
<ellipse cx="80" cy="300" rx="18" ry="26" fill="{body}" {S} transform="rotate(20 80 300)"/>
<ellipse cx="320" cy="300" rx="18" ry="26" fill="{body}" {S} transform="rotate(-20 320 300)"/>
<path d="M352 300 l12 20 l12 -20 z" fill="#2e9e5b" {S} stroke-width="4"/>
<rect x="358" y="278" width="12" height="22" fill="#2e9e5b" {S} stroke-width="4"/>
"""


# ------------------------------------------------------------------ 龜爺
def turtle(talk: bool) -> str:
    skin = "#bcd98d"
    return f"""
<defs>{grad("tb", "#e2f0c4", skin)}{grad("ts", "#f0c27a", "#c98d42")}</defs>
{shadow()}
<path d="M326 232 Q326 204 348 204 Q370 204 370 228" fill="none" stroke="{INK}" stroke-width="17" stroke-linecap="round"/>
<path d="M370 228 L 362 372" fill="none" stroke="{INK}" stroke-width="17" stroke-linecap="round"/>
<path d="M326 232 Q326 204 348 204 Q370 204 370 228 L 362 372" fill="none" stroke="#a8743f" stroke-width="9" stroke-linecap="round"/>
<ellipse cx="150" cy="368" rx="30" ry="15" fill="{skin}" {S}/>
<ellipse cx="250" cy="368" rx="30" ry="15" fill="{skin}" {S}/>
<ellipse cx="200" cy="300" rx="132" ry="72" fill="url(#ts)" {S}/>
<path d="M110 280 L140 262 L170 280 M230 280 L260 262 L290 280 M100 320 L130 300 M300 320 L270 300" fill="none" stroke="#9c6a32" stroke-width="5" stroke-linecap="round"/>
<ellipse cx="200" cy="318" rx="84" ry="48" fill="#f6e6b8" {S}/>
<path d="M140 318 H260 M200 278 V358" stroke="#d7bf86" stroke-width="5"/>
<ellipse cx="200" cy="182" rx="104" ry="92" fill="url(#tb)" {S}/>
<ellipse cx="160" cy="128" rx="28" ry="12" fill="#fff" opacity="0.6" transform="rotate(-20 160 128)"/>
<path d="M126 160 q8 -16 24 -10 q10 -12 24 -2 q6 12 -6 16 h-36 q-10 -2 -6 -4z" fill="#ffffff" {S} stroke-width="5"/>
<path d="M226 164 q-6 -12 6 -16 q14 -10 24 2 q16 -6 24 10 q4 2 -6 4 h-36z" fill="#ffffff" {S} stroke-width="5"/>
{eyes(192, 44, (9, 11))}
{blush(218, 80)}
{mouth(232, talk, 12)}
<path d="M180 256 Q186 300 200 312 Q214 300 220 256 Q200 266 180 256 Z" fill="#ffffff" {S} stroke-width="5"/>
<ellipse cx="72" cy="302" rx="18" ry="26" fill="{skin}" {S} transform="rotate(25 72 302)"/>
<ellipse cx="334" cy="262" rx="18" ry="24" fill="{skin}" {S} transform="rotate(-10 334 262)"/>
"""


CHARS = {"duoduo": bull, "kongkong": bear, "guiye": turtle}

RENDER_JS = r"""
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [inDir, outDir] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 640, height: 640 } });
  for (const f of fs.readdirSync(inDir).filter(f => f.endsWith('.svg'))) {
    await p.setContent(`<html><body style="margin:0;background:transparent">${fs.readFileSync(inDir + '/' + f, 'utf8')}</body></html>`);
    await p.locator('svg').screenshot({ path: `${outDir}/${f.replace('.svg', '.png')}`, omitBackground: true });
  }
  await b.close();
})();
"""


def main() -> None:
    svg_dir, png_dir = HERE / "svg", HERE / "png"
    svg_dir.mkdir(exist_ok=True)
    png_dir.mkdir(exist_ok=True)
    for name, fn in CHARS.items():
        for state, talk in (("idle", False), ("talk", True)):
            (svg_dir / f"{name}_{state}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="20 40 380 360" width="640" height="606">{fn(talk)}</svg>',
                "utf-8",
            )
    js = HERE / "_render.js"
    js.write_text(RENDER_JS)
    try:
        subprocess.run(["node", str(js), str(svg_dir), str(png_dir)], check=True)
    finally:
        js.unlink()
    print(sorted(p.name for p in png_dir.glob("*.png")))


if __name__ == "__main__":
    main()
