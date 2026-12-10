"""把 threads/posts.json 發到 Threads（官方 Threads API）。

第 1 則是主文，其餘依序「回覆上一則」串成一串。圖片要是公開網址，
GitHub Actions 會先把圖片推到 repo 的 threads-media 分支，再用 raw.githubusercontent.com 的網址。

環境變數：
    THREADS_ACCESS_TOKEN   長效權杖（GitHub Secret）
    THREADS_IMAGE_BASE     圖片網址前綴，例如 https://raw.githubusercontent.com/<owner>/<repo>/threads-media/<id>

用法：
    python -m yt_finance.threads_post out/yt_finance/<id>            # 真的發文
    python -m yt_finance.threads_post out/yt_finance/<id> --dry-run  # 只印出會發什麼
    python -m yt_finance.threads_post --refresh-token                # 換新的長效權杖（印出新權杖）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

API = "https://graph.threads.net/v1.0"
PUBLISHED = Path(__file__).resolve().parent / "published.json"


class Threads:
    def __init__(self, token: str):
        self.token = token
        self.user_id = self._get("me", fields="id,username")["id"]

    def _get(self, path: str, **params) -> dict:
        r = requests.get(f"{API}/{path}", params={**params, "access_token": self.token}, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"Threads API GET {path} 失敗：{r.status_code} {r.text[:300]}")
        return r.json()

    def _post(self, path: str, **params) -> dict:
        for attempt in range(4):
            r = requests.post(f"{API}/{path}", data={**params, "access_token": self.token}, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code >= 500 or "temporarily" in r.text:
                time.sleep(5 * (attempt + 1))
                continue
            break
        raise RuntimeError(f"Threads API POST {path} 失敗：{r.status_code} {r.text[:300]}")

    def _wait(self, container: str) -> None:
        """圖片容器要等 Meta 處理完（FINISHED）才能發。"""
        for _ in range(30):
            st = self._get(container, fields="status,error_message")
            if st.get("status") == "FINISHED":
                return
            if st.get("status") in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"媒體處理失敗：{st}")
            time.sleep(4)
        raise RuntimeError("等待媒體處理逾時")

    def publish(self, text: str, images: list[str], reply_to: str | None = None) -> str:
        base = {"text": text}
        if reply_to:
            base["reply_to_id"] = reply_to
        if not images:
            c = self._post(f"{self.user_id}/threads", media_type="TEXT", **base)["id"]
        elif len(images) == 1:
            c = self._post(f"{self.user_id}/threads", media_type="IMAGE", image_url=images[0], **base)["id"]
            self._wait(c)
        else:
            kids = []
            for url in images[:20]:
                k = self._post(f"{self.user_id}/threads", media_type="IMAGE", image_url=url, is_carousel_item="true")["id"]
                self._wait(k)
                kids.append(k)
            c = self._post(f"{self.user_id}/threads", media_type="CAROUSEL", children=",".join(kids), **base)["id"]
            self._wait(c)
        return self._post(f"{self.user_id}/threads_publish", creation_id=c)["id"]


def clean(text: str) -> str:
    """影片沒上傳（沒有連結）時，把含 {youtube_url} 的那一行拿掉。"""
    if "{youtube_url}" not in text:
        return text
    return "\n".join(ln for ln in text.split("\n") if "{youtube_url}" not in ln).strip()


def post_folder(folder: Path, dry: bool = False) -> None:
    posts = json.loads((folder / "threads" / "posts.json").read_text("utf-8"))
    meta = json.loads((folder / "metadata.json").read_text("utf-8")) if (folder / "metadata.json").exists() else {}
    key = f"threads_{meta.get('id', folder.name)}"
    done = json.loads(PUBLISHED.read_text("utf-8")) if PUBLISHED.exists() else {}
    if key in done and not dry:
        print(f"{key} 已經發過，跳過")
        return
    base = os.environ.get("THREADS_IMAGE_BASE", "").rstrip("/")
    posts = [{"text": clean(p["text"]), "images": [f"{base}/{im}" for im in p["images"]]} for p in posts]
    posts = [p for p in posts if p["text"] or p["images"]]
    if dry:
        for i, p in enumerate(posts):
            print(f"--- {'主文' if i == 0 else f'回覆 {i}'}（{len(p['text'])} 字，{len(p['images'])} 張圖）\n{p['text']}\n{p['images']}")
        return
    th = Threads(os.environ["THREADS_ACCESS_TOKEN"])
    first = last = None
    for i, p in enumerate(posts):
        last = th.publish(p["text"], p["images"], reply_to=last)
        first = first or last
        print(f"已發佈第 {i + 1}/{len(posts)} 則：{last}")
        time.sleep(3)
    done[key] = {"thread_id": first, "posts": len(posts), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    PUBLISHED.write_text(json.dumps(done, ensure_ascii=False, indent=2) + "\n", "utf-8")


def refresh_token() -> str:
    r = requests.get("https://graph.threads.net/refresh_access_token",
                     params={"grant_type": "th_refresh_token", "access_token": os.environ["THREADS_ACCESS_TOKEN"]}, timeout=60)
    if r.status_code != 200:
        sys.exit(f"權杖更新失敗：{r.status_code} {r.text[:300]}")
    j = r.json()
    print(f"新權杖有效 {j.get('expires_in', 0) // 86400} 天", file=sys.stderr)
    return j["access_token"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh-token", action="store_true")
    a = ap.parse_args()
    if a.refresh_token:
        print(refresh_token())
    elif a.folder:
        post_folder(Path(a.folder), a.dry_run)
    else:
        sys.exit(__doc__)
