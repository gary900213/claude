"""把字幕文字轉成適合 TTS 念的口語版本（台灣念法）。

例：
    "台股上漲 1,811 點，漲幅 4.61%" → "台股上漲一千八百一十一點，漲幅百分之四點六一"
    "11/27（五）" → "十一月二十七日星期五"
    "2026 年 10 月" → "二〇二六年十月"
"""
from __future__ import annotations

import re

DIGITS = "零一二三四五六七八九"
SMALL_UNITS = ["", "十", "百", "千"]
BIG_UNITS = ["", "萬", "億", "兆"]
WEEK = {"一": "一", "二": "二", "三": "三", "四": "四", "五": "五", "六": "六", "日": "日"}


def _group(n: int) -> str:
    """0～9999 → 中文，不含前導零。百、千位的 2 念「兩」。"""
    s, zero = "", False
    for i in range(3, -1, -1):
        d = n // 10 ** i % 10
        if d == 0:
            zero = bool(s)
            continue
        if zero:
            s += "零"
            zero = False
        digit = "兩" if d == 2 and i >= 2 else DIGITS[d]
        s += digit + SMALL_UNITS[i]
    return s


def int2zh(n: int) -> str:
    if n == 0:
        return "零"
    if n < 0:
        return "負" + int2zh(-n)
    groups = []
    while n:
        groups.append(n % 10000)
        n //= 10000
    out, need_zero = "", False
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            need_zero = bool(out)
            continue
        if out and (need_zero or g < 1000):
            out += "零"
        part = _group(g)
        if part == "二" and i > 0:  # 2 萬 → 兩萬
            part = "兩"
        out += part + BIG_UNITS[i]
        need_zero = False
    if out.startswith("一十"):  # 15 → 十五
        out = out[1:]
    return out


def num2zh(text: str) -> str:
    text = text.replace(",", "")
    neg = text.startswith("-")
    text = text.lstrip("+-")
    if "." in text:
        a, b = text.split(".", 1)
        s = int2zh(int(a or 0)) + "點" + "".join(DIGITS[int(c)] for c in b)
    else:
        s = int2zh(int(text))
    return ("負" if neg else "") + s


NUM = r"[+-]?\d[\d,]*(?:\.\d+)?"


def speak(text: str) -> str:
    t = text
    for a, b in (("▲", ""), ("▼", ""), ("｜", "，"), ("S&P 500", "標普五百"), ("S&P", "標普"), ("BTC", "比特幣"), ("YoY", "年增率"),
                 ("～", "到"), ("…", "，")):
        t = t.replace(a, b)
    t = t.replace("165", "一六五")  # 反詐騙專線要一個一個數字念
    # 日期：11/27（五）→ 十一月二十七日星期五
    t = re.sub(r"(\d{1,2})/(\d{1,2})（([一二三四五六日])）",
               lambda m: f"{int2zh(int(m[1]))}月{int2zh(int(m[2]))}日星期{WEEK[m[3]]}", t)
    t = re.sub(r"(?<![\d.])(\d{1,2})/(\d{1,2})(?![\d/])", lambda m: f"{int2zh(int(m[1]))}月{int2zh(int(m[2]))}日", t)
    # 年份逐字念：2026 年 → 二〇二六年
    t = re.sub(r"(\d{4})\s*年", lambda m: "".join("〇一二三四五六七八九"[int(c)] for c in m[1]) + "年", t)
    # 百分比、基點
    t = re.sub(rf"({NUM})\s*%", lambda m: ("負" if m[1].startswith("-") else "") + "百分之" + num2zh(m[1].lstrip("+-")), t)
    # 其他數字
    t = re.sub(NUM, lambda m: num2zh(m[0]), t)
    t = re.sub(r"\s+", "", t)  # 中文不需要空白，避免奇怪的停頓
    return t


if __name__ == "__main__":
    for s in ["台股上漲 1,811 點，漲幅 4.61%，收在 41,120 點！", "11/27（五）外資賣超 296.3 億", "2026 年 10 月 CPI 3.0%",
              "成交金額 6,296 億，是 20 日均量的 1.12 倍", "10 年期殖利率 4.94%，上升 9 個基點", "202 檔", "1,000,000", "-0.25%", "VIX 23.81"]:
        print(s, "→", speak(s))
