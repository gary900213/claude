"""把影片腳本轉成 Threads 串文（一魚兩吃）。

輸出到 <影片資料夾>/threads/：
    posts.json   每一則貼文：{"text": ..., "images": ["01.png", ...]}，第 1 則是主文，其餘依序回覆在下面
    01.png ...   貼文圖片（影片裡的圖卡加上底色和頻道名稱）
    preview.md   人看的預覽

規則（Threads 平台限制）：
- 每則文字最多 500 字，這裡抓 480 字保險
- 每則貼文最多 1 個主題標籤
- 單張圖或 2～20 張輪播
最後一則會放 {youtube_url}，上傳影片後再替換成真正的連結。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from yt_finance.render import CHANNEL, CHARS, bold_font, font

LIMIT = 480
EMOJI = {"duoduo": "🐂", "kongkong": "🐻", "guiye": "🐢"}
DISCLAIMER = "⚠️ 內容為資訊整理與理財觀念分享，不構成投資建議。"


def card_image(visual: Image.Image, out: Path) -> None:
    """圖卡放到米色底圖上，加上頻道名稱。"""
    v = visual.convert("RGBA")
    pad, foot = 48, 70
    w = max(1080, v.width + pad * 2)
    scale = (w - pad * 2) / v.width
    v = v.resize((int(v.width * scale), int(v.height * scale)), Image.LANCZOS)
    img = Image.new("RGBA", (w, v.height + pad * 2 + foot), (250, 248, 243, 255))
    img.alpha_composite(v, (pad, pad))
    d = ImageDraw.Draw(img)
    f = bold_font(34)
    d.text((pad, img.height - foot), CHANNEL, font=f, fill=(201, 141, 66))
    img.convert("RGB").save(out, quality=92)


def _chunks(lines: list[str], header: str) -> list[str]:
    """把多行文字切成每則不超過 LIMIT 字的貼文。"""
    posts, cur = [], header
    for ln in lines:
        add = ("\n\n" if cur else "") + ln
        if len(cur) + len(add) > LIMIT and cur != header:
            posts.append(cur)
            cur = f"{header}（續）\n\n{ln}" if header else ln
        else:
            cur += add
    if cur and cur != header:
        posts.append(cur)
    return posts


CJK = r"\u3400-\u9fff"


def tidy(text: str) -> str:
    """中文和英文／數字之間補半形空格（台股20 → 台股 20、500漲 → 500 漲）。"""
    text = re.sub(rf"([{CJK}])([A-Za-z0-9+\-])", r"\1 \2", text)
    text = re.sub(rf"([A-Za-z0-9%])([{CJK}])", r"\1 \2", text)
    return re.sub(r"(\d) ([萬億元點年月日天家倍個檔張股]|bp)", r"\1 \2", text)


def build(ep: dict, out_dir: Path, youtube_url: str = "{youtube_url}") -> list[dict]:
    th = ep.get("thread", {})
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    n_img = [0]

    def save(visual) -> str:
        n_img[0] += 1
        name = f"{n_img[0]:02d}.png"
        card_image(visual, out_dir / name)
        return name

    # 有「貼文專用文案」就直接用（精簡條列、有鉤子），沒有才從影片腳本轉
    if ep.get("thread_posts"):
        posts = []
        for p in ep["thread_posts"]:
            text = tidy(p["text"]).replace("{youtube_url}", youtube_url)
            if len(text) > 500:
                print(f"⚠️ 貼文超過 500 字（{len(text)}），會被截斷：{text[:30]}…")
            posts.append({"text": text[:500], "images": [save(v) for v in p.get("visuals", [])[:20]]})
        (out_dir / "posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2), "utf-8")
        write_preview(posts, out_dir)
        return posts

    # 依章節分組（沒有章節的整支當一組）
    groups: list[tuple[str, list[dict]]] = []
    for seg in ep["segments"]:
        if seg.get("video_only"):
            continue
        name = seg.get("chapter") or ""
        if not groups or groups[-1][0] != name:
            groups.append((name, []))
        groups[-1][1].append(seg)
    if th.get("skip_first_chapter") and len(groups) > 1:
        first = groups.pop(0)
        first_visual = next((s["visual"] for s in first[1] if s.get("visual") is not None), None)
    else:
        first_visual = None

    # 主文：標題＋重點條列＋提問
    pts = "\n".join(f"▪️ {p}" for p in th.get("points", []))
    main = f"【{th.get('title', ep['title'])}】\n\n{pts}\n\n{th.get('ask', '')}".strip()
    if th.get("tag"):
        main += f"\n\n#{th['tag']}"
    main_imgs = [save(first_visual)] if first_visual is not None else []
    if not main_imgs:  # 沒有開場圖卡就用第一張圖
        v = next((s["visual"] for s in ep["segments"] if s.get("visual") is not None), None)
        if v is not None:
            main_imgs = [save(v)]
    posts = [{"text": main[:500], "images": main_imgs}]

    # 每個章節一則（太長就切），對話保留角色
    for name, segs in groups:
        lines = [f"{EMOJI[s['who']]} {CHARS[s['who']]['name']}：{s['text']}" for s in segs]
        visuals = [s["visual"] for s in segs if s.get("visual") is not None]
        chunks = _chunks(lines, f"📌 {name}" if name else "")
        for i, text in enumerate(chunks):
            imgs = [save(v) for v in visuals[:20]] if i == 0 and visuals else []
            posts.append({"text": text, "images": imgs})

    posts.append({"text": f"🎬 完整影片：{youtube_url}\n\n{DISCLAIMER}\n角色為原創卡通角色。", "images": []})
    (out_dir / "posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2), "utf-8")
    write_preview(posts, out_dir)
    return posts


def write_preview(posts: list[dict], out_dir: Path) -> None:
    md = []
    for i, p in enumerate(posts, 1):
        md.append(f"### {'主文' if i == 1 else f'回覆 {i - 1}'}（{len(p['text'])} 字）\n")
        md.append(p["text"].replace("{youtube_url}", "（上傳後自動填入）") + "\n")
        for im in p["images"]:
            md.append(f"![]({im})")
        md.append("\n---\n")
    (out_dir / "preview.md").write_text("\n".join(md), "utf-8")
    write_html(posts, out_dir)


def write_html(posts: list[dict], out_dir: Path) -> None:
    """仿 Threads 樣式的預覽頁（圖片內嵌，單一檔案就能打開）。"""
    import base64
    import html

    items = []
    for i, p in enumerate(posts):
        imgs = "".join(
            f'<img src="data:image/png;base64,{base64.b64encode((out_dir / im).read_bytes()).decode()}">' for im in p["images"])
        text = html.escape(p["text"].replace("{youtube_url}", "（上傳後自動填入）"))
        items.append(f'<div class="post"><div class="avatar">🐢</div><div class="body"><div class="name">{html.escape(CHANNEL)}'
                     f'<span>{"主文" if i == 0 else f"回覆 {i}"}・{len(p["text"])} 字</span></div><div class="text">{text}</div>'
                     f'<div class="imgs{" carousel" if len(p["images"]) > 1 else ""}">{imgs}</div></div></div>')
    page = f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Threads 預覽</title><style>
:root{{--bg:#fff;--fg:#111;--muted:#888;--line:#e5e5e5}}
@media (prefers-color-scheme:dark){{:root{{--bg:#101010;--fg:#f3f3f3;--muted:#8a8a8a;--line:#2a2a2a}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,"Noto Sans TC","PingFang TC",sans-serif}}
main{{max-width:620px;margin:0 auto;padding:16px}}
.post{{display:flex;gap:12px;padding:16px 0;border-bottom:1px solid var(--line);position:relative}}
.post:not(:last-child) .avatar::after{{content:"";position:absolute;left:19px;top:60px;bottom:-4px;width:2px;background:var(--line)}}
.avatar{{width:40px;height:40px;border-radius:50%;background:#f3e6cf;display:grid;place-items:center;font-size:22px;flex:none}}
.body{{min-width:0;flex:1}}.name{{font-weight:700}}.name span{{font-weight:400;color:var(--muted);margin-left:8px;font-size:13px}}
.text{{white-space:pre-wrap;margin:4px 0 8px}}
.imgs img{{width:100%;border-radius:10px;border:1px solid var(--line);display:block}}
.carousel{{display:flex;gap:8px;overflow-x:auto;scroll-snap-type:x mandatory}}.carousel img{{width:82%;flex:none;scroll-snap-align:start}}
</style></head><body><main>{''.join(items)}</main></body></html>"""
    (out_dir / "preview.html").write_text(page, "utf-8")
