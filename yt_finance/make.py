"""產生財經頻道影片。

    python -m yt_finance.make daily            # 每日盤勢（16:9）
    python -m yt_finance.make macro            # 美國經濟數據解讀（16:9），有新一個月的數據才會做
    python -m yt_finance.make lesson           # 賺錢心經 Shorts（9:16），挑下一個沒發過的
    python -m yt_finance.make lesson --id 009_scam
    python -m yt_finance.make guide            # 賺錢心經完整版（16:9，有章節與計算圖表）
    加上 --force 可以忽略「已經發布過」的檢查
    加上 --threads-only 只產生 Threads 串文（輸出在 <影片資料夾>/threads/），不做影片
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from yt_finance import daily, data, episodes, threads
from yt_finance.render import chapters_text, render, thumbnail, write_meta

ROOT = Path(__file__).resolve().parent
PUBLISHED = ROOT / "published.json"


def published() -> dict:
    return json.loads(PUBLISHED.read_text("utf-8")) if PUBLISHED.exists() else {}


def output(**kv) -> None:
    p = os.environ.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def build(kind: str, lesson_id: str | None, force: bool) -> dict | None:
    done = {} if force else published()
    if kind in ("lesson", "guide"):
        lessons = [t for t in episodes.load_lessons() if kind == "lesson" or t.get("long")]
        key = (lambda t: t["id"]) if kind == "lesson" else (lambda t: f"guide_{t['id']}")
        pick = next((t for t in lessons if t["id"] == lesson_id), None) if lesson_id else next(
            (t for t in lessons if key(t) not in done), None)
        if pick is None:
            sys.exit("賺錢心經題庫已經用完（或找不到指定的 id），請在 yt_finance/lessons/ 新增腳本。")
        return episodes.lesson(pick) if kind == "lesson" else episodes.guide(pick)
    m = data.market()
    if "^TWII" not in m:
        sys.exit("抓不到台股資料")
    if kind == "daily":
        d = m["^TWII"].date
        ep = daily.daily(m, data.institutional(until=d), data.tw_breadth_sectors(d), data.tw_turnover(d), data.tw_margin(d))
    else:
        mac = data.macro()
        if mac is None:
            print("抓不到經濟數據，這次跳過")
            return None
        ep = episodes.macro(mac, m)
    if ep["id"] in done:
        print(f"{ep['id']} 已經發布過，跳過")
        return None
    return ep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["daily", "macro", "lesson", "guide"])
    ap.add_argument("--id")
    ap.add_argument("--out", default="out/yt_finance")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--threads-only", action="store_true", help="只產生 Threads 貼文，不做影片（快速檢查用）")
    a = ap.parse_args()
    ep = build(a.kind, a.id, a.force)
    if ep is None:
        output(skip="true")
        return
    out = Path(a.out) / ep["id"]
    print(f"製作：{ep['title']}（{len(ep['segments'])} 句）")
    posts = threads.build(ep, out / "threads")
    print(f"Threads 串文：{len(posts)} 則 → {out}/threads/preview.md")
    if a.threads_only:
        return
    res = render(ep["segments"], ep["label"], out, tall=ep["tall"])
    thumbnail(ep["thumb"], ep["thumb_who"], out / "thumbnail.jpg")
    chap = chapters_text(res["chapters"])
    desc = ep["description"] + (f"\n\n📌 章節\n{chap}" if chap else "")
    write_meta(out, ep["id"], ep["title"], desc, ep["tags"])
    print(f"完成：{out}/video.mp4（{res['total']:.0f} 秒）")
    output(skip="false", dir=str(out))


if __name__ == "__main__":
    main()
