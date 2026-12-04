"""動態圖卡：把圖表做成動畫片段（線條畫出來、數字跳上去、表格一列列滑入）。

做法：stage.html 用 SVG 畫每一格，record.js 用 Chromium 逐格截圖，ffmpeg 合成 MP4。
需要 Node.js 和 Playwright（GitHub Actions 會自動安裝）。沒有 Playwright 時會自動退回靜態圖卡。
"""
from __future__ import annotations

import functools
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FPS = 24


def duration(spec: dict) -> float:
    """每種動畫需要的秒數（動完後影片會停在最後一格）。"""
    t = spec["type"]
    if t == "line":
        return 0.8 + spec.get("draw", 3.0) + 1.0
    if t == "grid":
        return 0.7 + len(spec["rows"]) * spec.get("stagger", 0.45) + 1.4
    if t == "recovery":
        return 0.8 + len(spec["losses"]) * spec.get("stagger", 0.9) + 1.2
    if t == "points":
        return 0.9 + len(spec["points"]) * spec.get("stagger", 0.6) + 0.8
    if t == "big":
        return 1.3 + 0.35 * len(spec.get("lines", [])) + 0.8
    if t == "bars":
        return 3.8
    if t == "hbar":
        return 0.5 + len(spec["items"]) * 0.22 + 1.0
    if t == "dividend":
        return 3.8 + 0.5 * len(spec.get("outcomes", [])) + 0.8
    return 4.0


@functools.lru_cache(maxsize=1)
def available() -> bool:
    if not shutil.which("node"):
        return False
    env = _env()
    return subprocess.run(["node", "-e", "require('playwright')"], env=env, capture_output=True).returncode == 0


def _env() -> dict:
    env = dict(os.environ)
    try:
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        root = ""
    paths = [str(HERE.parent.parent / "node_modules"), root, env.get("NODE_PATH", "")]
    env["NODE_PATH"] = os.pathsep.join(p for p in paths if p)
    return env


def record(spec: dict, out_mp4: Path) -> float:
    """錄成 MP4，回傳秒數。"""
    secs = duration(spec)
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "spec.json"
        sp.write_text(json.dumps(spec, ensure_ascii=False), "utf-8")
        frames = Path(tmp) / "f"
        frames.mkdir()
        subprocess.run(["node", str(HERE / "record.js"), str(sp), str(frames), str(FPS), f"{secs:.2f}"],
                       check=True, env=_env())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out_mp4)], check=True)
    return secs
