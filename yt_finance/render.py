"""通用的「角色對話＋圖卡」影片產生器（16:9 長片或 9:16 Shorts）。

腳本是一串 segment：
    {"who": "duoduo" | "kongkong" | "guiye", "text": "台詞", "visual": PIL.Image 或 None}
visual 是畫面中間的圖卡（走勢圖、數字卡…），None 代表沿用上一張。
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from yt_calm.make_video import ambient_music, find_font, make_background
from yt_finance import motion
from yt_finance.speech import speak

ROOT = Path(__file__).resolve().parent
CHAR_DIR = ROOT / "characters" / "png"
SR = 44100
FPS = 24
CHANNEL = os.environ.get("YTF_CHANNEL", "龜爺財經小學堂")

# 每個角色的聲音候選：(voice, rate, pitch)。第一個不能用時自動換下一個。
CHARS = {
    "duoduo": {"name": "多多", "color": (232, 69, 60),
               "voices": [("zh-TW-YunJheNeural", "+8%", "+12Hz"), ("zh-CN-YunxiNeural", "+6%", "+4Hz")]},
    "kongkong": {"name": "空空", "color": (46, 158, 91),
                 "voices": [("zh-TW-HsiaoYuNeural", "+2%", "-2Hz"), ("zh-TW-HsiaoChenNeural", "+0%", "-4Hz")]},
    "guiye": {"name": "龜爺", "color": (201, 141, 66),
              "voices": [("zh-TW-YunJheNeural", "-10%", "-14Hz"), ("zh-CN-YunyangNeural", "-10%", "-8Hz")]},
}
ORDER = ["duoduo", "kongkong", "guiye"]


@dataclass
class Layout:
    w: int
    h: int
    header: tuple[int, int, int, int]
    panel: tuple[int, int, int, int]
    slots: list[tuple[int, int, int, int]]  # 每個角色的位置 (x, y, w, h)，依 ORDER
    sub: tuple[int, int, int, int]
    sub_font: int
    char_h: int


WIDE = Layout(
    1920, 1080,
    header=(0, 0, 1920, 92),
    panel=(48, 112, 1412, 792),
    slots=[(1440, 104 + i * 318, 450, 318) for i in range(3)],
    sub=(48, 816, 1412, 1044),
    sub_font=50,
    char_h=240,
)
TALL = Layout(
    1080, 1920,
    header=(0, 0, 1080, 150),
    panel=(40, 175, 1040, 1135),
    slots=[(i * 360, 1160, 360, 360) for i in range(3)],
    sub=(40, 1545, 1040, 1850),
    sub_font=54,
    char_h=280,
)


# ------------------------------------------------------------------ 共用小工具
_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def _load(path: str, size: int) -> ImageFont.FreeTypeFont:
    """ttc 字型檔裡有多個語言版本，挑繁體中文（TC）那一個。"""
    key = (path, size)
    if key not in _cache:
        chosen = ImageFont.truetype(path, size)
        for i in range(8):
            try:
                f = ImageFont.truetype(path, size, index=i)
            except OSError:
                break
            if "TC" in f.getname()[0]:
                chosen = f
                break
        _cache[key] = chosen
    return _cache[key]


@lru_cache(maxsize=1)
def _fp() -> str:
    return find_font()[0]


def font(size: int) -> ImageFont.FreeTypeFont:
    return _load(_fp(), size)


def bold_font(size: int) -> ImageFont.FreeTypeFont:
    p = _fp()
    bold = p.replace("Regular", "Bold")
    return _load(bold if bold != p and Path(bold).exists() else p, size)


NO_LINE_START = set("，。、；：！？）」』%,.!?)")


def wrap(text: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if f.getlength(cur + ch) > maxw and cur:
            if ch in NO_LINE_START:  # 標點不放行首
                cur += ch
                continue
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def rounded(draw: ImageDraw.ImageDraw, box, r, fill, outline=None, width=0):
    draw.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def char_img(who: str, state: str, height: int) -> Image.Image:
    im = Image.open(CHAR_DIR / f"{who}_{state}.png").convert("RGBA")
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    s = min(w / im.width, h / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


# ------------------------------------------------------------------ 畫面
def char_pos(L: Layout, i: int, who: str) -> tuple[int, int]:
    x, y, w, h = L.slots[i]
    im = char_img(who, "idle", L.char_h)
    return x + (w - im.width) // 2, y + 4


def base_frame(L: Layout, bg: Image.Image, label: str, visual: Image.Image | None, seg: dict) -> Image.Image:
    img = bg.copy().convert("RGBA")
    d = ImageDraw.Draw(img)
    # 標題列
    x0, y0, x1, y1 = L.header
    d.rectangle(L.header, fill=(10, 20, 40, 200))
    hf = bold_font(44 if L is WIDE else 50)
    if L is WIDE:
        d.text((40, (y1 - 44) // 2 - 4), CHANNEL, font=hf, fill=(255, 214, 120))
        lf = font(40)
        d.text((x1 - 40 - lf.getlength(label), (y1 - 40) // 2 - 4), label, font=lf, fill=(235, 240, 250))
    else:
        d.text(((x1 - hf.getlength(CHANNEL)) // 2, 18), CHANNEL, font=hf, fill=(255, 214, 120))
        lf = font(40)
        d.text(((x1 - lf.getlength(label)) // 2, 86), label, font=lf, fill=(235, 240, 250))
    # 圖卡
    px0, py0, px1, py1 = L.panel
    rounded(d, L.panel, 28, fill=(250, 248, 243, 255))
    if visual is not None:
        v = fit(visual.convert("RGBA"), px1 - px0 - 40, py1 - py0 - 40)
        img.alpha_composite(v, (px0 + (px1 - px0 - v.width) // 2, py0 + (py1 - py0 - v.height) // 2))
    # 角色：說話的人留空（之後疊上會動的版本），其他人半透明
    for i, who in enumerate(ORDER):
        x, y, w, h = L.slots[i]
        speaking = who == seg["who"]
        if not speaking:
            im = char_img(who, "idle", L.char_h)
            alpha = im.getchannel("A").point(lambda a: a * 0.45)
            im.putalpha(alpha)
            img.alpha_composite(im, char_pos(L, i, who))
        c = CHARS[who]
        nf = bold_font(34)
        name = c["name"]
        tw = nf.getlength(name)
        tx, ty = x + (w - tw) // 2, y + L.char_h + 14
        if speaking:
            rounded(d, (tx - 18, ty - 6, tx + tw + 18, ty + 46), 22, fill=c["color"] + (255,))
            d.text((tx, ty - 2), name, font=nf, fill=(255, 255, 255))
        else:
            d.text((tx, ty - 2), name, font=nf, fill=(200, 205, 220))
    # 字幕框
    sx0, sy0, sx1, sy1 = L.sub
    c = CHARS[seg["who"]]
    rounded(d, L.sub, 26, fill=(255, 255, 255, 240), outline=c["color"] + (255,), width=6)
    sf = font(L.sub_font)
    lines = wrap(seg["text"], sf, sx1 - sx0 - 70)
    if len(lines) > 3:  # 太長就縮小字
        sf = font(int(L.sub_font * 0.82))
        lines = wrap(seg["text"], sf, sx1 - sx0 - 70)
    lh = sf.size * 1.35
    ty = sy0 + (sy1 - sy0 - lh * len(lines)) / 2
    for ln in lines:
        d.text((sx0 + 35, ty), ln, font=sf, fill=(40, 40, 50))
        ty += lh
    return img.convert("RGB")


# ------------------------------------------------------------------ 聲音
async def _say(text: str, voice: tuple[str, str, str], out: Path) -> bool:
    import edge_tts

    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    for attempt in range(3):
        try:
            await edge_tts.Communicate(text, voice[0], rate=voice[1], pitch=voice[2], proxy=proxy).save(str(out))
            if out.exists() and out.stat().st_size > 0:
                return True
        except Exception:
            pass
        await asyncio.sleep(1.5 * (attempt + 1))
    return False


def synth_all(segments: list[dict], work: Path) -> None:
    """每個角色的所有台詞用同一個聲音；只要有一句失敗，就整批換下一個候選聲音重做，避免影片中途換聲音。"""
    for who in ORDER:
        idx = [i for i, s in enumerate(segments) if s["who"] == who]
        if not idx:
            continue
        for voice in CHARS[who]["voices"]:
            ok = all(
                asyncio.run(_say(speech_for(segments[i].get("say", segments[i]["text"])), voice, work / f"s{i}.mp3"))
                for i in idx
            )
            if ok:
                print(f"　{CHARS[who]['name']} 使用聲音 {voice[0]}")
                break
        else:
            raise RuntimeError(f"{who} 所有候選聲音都失敗")


def read_mono(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def speech_for(text: str) -> str:
    return speak(text)


def normalize(a: np.ndarray, target_db: float = -20.0) -> np.ndarray:
    """把每句的音量調到差不多（RMS），三個角色聽起來才不會忽大忽小。"""
    loud = a[np.abs(a) > 0.02]
    rms = float(np.sqrt(np.mean(loud ** 2))) if loud.size else 0.0
    if rms < 1e-4:
        return a
    g = 10 ** (target_db / 20) / rms
    return np.clip(a * g, -0.98, 0.98)


def gap_before(segments: list[dict], i: int) -> float:
    """句子之間的停頓：換章節最長，換圖卡次之，換人說話再次之，同一人連續說最短。"""
    if i == 0:
        return 0.0
    prev, cur = segments[i - 1], segments[i]
    if cur.get("chapter") and cur.get("chapter") != prev.get("chapter"):
        return 0.9
    if cur.get("visual") is not None:
        return 0.65
    if cur["who"] != prev["who"]:
        return 0.42
    return 0.22


# ------------------------------------------------------------------ 主流程
def render(segments: list[dict], label: str, out_dir: Path, tall: bool = False, music_seed: int = 3) -> dict:
    L = TALL if tall else WIDE
    out_dir.mkdir(parents=True, exist_ok=True)
    bg = make_background(["#13203b", "#27477a"], (L.w, L.h), music_seed)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        # 1. 每句配音
        audio, times, t = [np.zeros(int(0.6 * SR), np.float32)], [], 0.6
        synth_all(segments, work)
        for i, seg in enumerate(segments):
            g = gap_before(segments, i)
            audio.append(np.zeros(int(g * SR), np.float32))
            t += g
            mp3, wav = work / f"s{i}.mp3", work / f"s{i}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", str(SR), str(wav)], check=True)
            a = normalize(read_mono(wav))
            nz = np.flatnonzero(np.abs(a) > 0.01)
            if nz.size:
                a = a[max(nz[0] - 600, 0): nz[-1] + 1500]
            dur = len(a) / SR
            times.append((t, t + dur))
            audio.append(a)
            t += dur
        audio.append(np.zeros(int(1.8 * SR), np.float32))
        voice = np.concatenate(audio)
        total = len(voice) / SR
        music = ambient_music(total, music_seed)
        v = voice / (np.abs(voice).max() + 1e-9) * 0.9
        mix = np.stack([v, v], 1) + music * 0.09
        mix /= max(1.0, np.abs(mix).max() / 0.95)
        with wave.open(str(work / "mix.wav"), "wb") as w:
            w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

        # 2. 每句一張底圖
        visual, concat, chap = None, [], None
        for i, seg in enumerate(segments):
            if seg.get("visual") is not None:
                visual = seg["visual"]
            f = work / f"f{i:03d}.png"
            chap = seg.get("chapter") or chap
            base_frame(L, bg, f"{label}｜{chap}" if chap else label, visual, seg).save(f)
            start = 0 if i == 0 else times[i][0]
            end = times[i + 1][0] if i + 1 < len(segments) else total
            concat.append(f"file '{f}'\nduration {end - start:.3f}")
        concat.append(f"file '{work / f'f{len(segments) - 1:03d}.png'}'\nduration 1")
        (work / "list.txt").write_text("\n".join(concat))

        # 3. 動態圖卡：在圖卡區播放動畫，播完停在最後一格，直到換下一張圖卡
        inputs = ["-f", "concat", "-safe", "0", "-i", str(work / "list.txt")]
        chains, last, k = [f"[0:v]fps={FPS},trim=duration={total:.2f}[b0]"], "[b0]", 1
        use_motion = os.environ.get("YTF_MOTION", "1") != "0" and motion.available()
        vis_starts = [0.0 if i == 0 else times[i][0] for i, sg in enumerate(segments) if sg.get("visual") is not None]
        px0, py0 = L.panel[0] + 20, L.panel[1] + 20
        for i, seg in enumerate(segments):
            spec = seg.get("anim")
            if not (use_motion and spec):
                continue
            start = 0.0 if i == 0 else times[i][0]
            end = next((v for v in vis_starts if v > start + 0.01), total)
            clip = work / f"m{i:03d}.mp4"
            try:
                secs = motion.record(spec, clip)
            except Exception as e:  # 動畫失敗就用靜態圖卡，不影響整支影片
                print(f"⚠️ 動態圖卡失敗，改用靜態圖：{e}")
                continue
            hold = max(0.0, end - start - secs) + 0.1
            inputs += ["-i", str(clip)]
            chains.append(f"[{k}:v]tpad=stop_mode=clone:stop_duration={hold:.2f},setpts=PTS-STARTPTS+{start:.2f}/TB[mv{k}]")
            chains.append(f"{last}[mv{k}]overlay=x={px0}:y={py0}:enable='between(t,{start:.2f},{end:.2f})':eof_action=pass[mo{k}]")
            last, k = f"[mo{k}]", k + 1
        if k > 1:
            print(f"　動態圖卡 {k - 1} 段")

        # 4. 說話的角色：上下彈動＋嘴巴開合
        for i, who in enumerate(ORDER):
            spans = [(0.0 if j == 0 else times[j][0], times[j][1]) for j, s in enumerate(segments) if s["who"] == who]
            if not spans:
                continue
            on = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in spans)
            x, y = char_pos(L, i, who)
            for state in ("idle", "talk"):
                p = work / f"{who}_{state}.png"
                char_img(who, state, L.char_h).save(p)
                inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(p)]
            yexpr = f"{y}-6*abs(sin(2*PI*t*1.7))"
            chains.append(f"{last}[{k}:v]overlay=x={x}:y='{yexpr}':enable='{on}'[c{k}]")
            chains.append(f"[c{k}][{k + 1}:v]overlay=x={x}:y='{yexpr}':enable='({on})*lt(mod(t,0.26),0.13)'[c{k + 1}]")
            last, k = f"[c{k + 1}]", k + 2
        chains.append(f"{last}fade=in:st=0:d=0.6,fade=out:st={total - 1.2:.2f}:d=1.2,format=yuv420p[v]")
        inputs += ["-i", str(work / "mix.wav")]
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(chains),
             "-map", "[v]", "-map", f"{k}:a", "-t", f"{total:.2f}", "-r", str(FPS),
             "-c:v", "libx264", "-preset", "medium", "-crf", "21",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_dir / "video.mp4")],
            check=True,
        )
    # YouTube 章節：每個 chapter 第一次出現的時間
    chapters, seen = [], set()
    for i, seg in enumerate(segments):
        c = seg.get("chapter")
        if c and c not in seen:
            seen.add(c)
            chapters.append((0.0 if not chapters else times[i][0], c))
    return {"total": total, "chapters": chapters}


def chapters_text(chapters: list[tuple[float, str]]) -> str:
    if len(chapters) < 3:
        return ""
    return "\n".join(f"{int(t // 60):02d}:{int(t % 60):02d} {name}" for t, name in chapters)


def thumbnail(lines: list[tuple[str, tuple[int, int, int]]], who: str, out: Path) -> None:
    """縮圖：左邊大字（每行可指定顏色），右邊角色。"""
    img = make_background(["#13203b", "#27477a"], (1280, 720), 5).convert("RGBA")
    ch = char_img(who, "talk", 500)
    img.alpha_composite(ch, (1280 - ch.width - 10, 720 - ch.height - 30))
    d = ImageDraw.Draw(img)
    room = 1280 - ch.width - 60
    y = 70
    for text, color in lines:
        size = 120
        f = bold_font(size)
        while f.getlength(text) > room and size > 50:
            size -= 6
            f = bold_font(size)
        for dx, dy in ((-5, 0), (5, 0), (0, -5), (0, 5), (4, 4), (-4, 4), (4, -4), (-4, -4)):
            d.text((50 + dx, y + dy), text, font=f, fill=(10, 15, 30))
        d.text((50, y), text, font=f, fill=color)
        y += int(size * 1.3)
    d.text((50, 650), CHANNEL, font=bold_font(40), fill=(255, 214, 120))
    img.convert("RGB").save(out, quality=92)


def write_meta(out_dir: Path, id_: str, title: str, description: str, tags: list[str]) -> None:
    disclaimer = "\n\n⚠️ 本頻道內容僅供教育與資訊分享，不構成任何投資建議。投資有風險，請自行判斷並承擔盈虧。\n本影片角色為原創卡通角色，旁白為 AI 合成語音。"
    meta = {"id": id_, "title": title[:100], "description": description + disclaimer, "tags": tags}
    (out_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
