"""三種節目的腳本產生器。全部由真實數據＋固定句型組成，不靠 AI 自由發揮，數字不會亂講。

- daily：每日盤勢（在 daily.py）
- macro：美國經濟數據解讀（CPI、核心 CPI、就業）
- lesson：賺錢心經 Shorts（題庫在 lessons/*.json）
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from yt_finance import cards
from yt_finance.cards import DOWN, UP, color_of, fmt, pct
from yt_finance.data import Series
from yt_finance.render import TALL, WIDE

ROOT = Path(__file__).resolve().parent
EMOJI = {"duoduo": "🐂", "kongkong": "🐻", "guiye": "🐢"}
NAMES = {"duoduo": "多多", "kongkong": "空空", "guiye": "龜爺"}
WEEK = "一二三四五六日"
PANEL_W = (WIDE.panel[2] - WIDE.panel[0] - 40, WIDE.panel[3] - WIDE.panel[1] - 40)
PANEL_T = (TALL.panel[2] - TALL.panel[0] - 40, TALL.panel[3] - TALL.panel[1] - 40)


def md(d: dt.date) -> str:
    return f"{d.month}/{d.day}"


def mdw(d: dt.date) -> str:
    return f"{d.month}/{d.day}（{WEEK[d.weekday()]}）"


def move_word(chg: float) -> str:
    if chg >= 1.5:
        return "大漲"
    if chg > 0:
        return "上漲"
    if chg <= -1.5:
        return "大跌"
    if chg < 0:
        return "下跌"
    return "持平"


def up_down(x: float, up="漲", down="跌") -> str:
    return up if x > 0 else down


def side(x: float) -> str:
    """數字為正由多多講、為負由空空講。"""
    return "duoduo" if x > 0 else "kongkong"


def rel(s: Series, n: int) -> str:
    return "站上" if s.last > s.ma(n) else "跌破"


# ================================================================== 每日盤勢
CLOSINGS = [
    "市場每天都在變，但好公司的價值不會因為一天的漲跌就改變。",
    "漲的時候不要太貪心，跌的時候也不要太害怕，照著自己的計畫走就好。",
    "短線的波動像天氣，長期的趨勢才像氣候。別被一天的雨淋到就放棄整個季節。",
    "投資最重要的不是猜對方向，而是控制好部位，讓自己猜錯的時候也睡得著。",
    "看盤可以，但別讓盤看你。顧好工作和身體，才是最穩的資產。",
]


# ================================================================== 經濟數據
def macro(mac: dict, m: dict[str, Series]) -> dict:
    segs: list[dict] = []
    say = lambda who, text, visual=None: segs.append({"who": who, "text": text, "visual": visual, "anim": getattr(visual, "anim", None)})
    cpi, cpi0 = mac["cpi_yoy"], mac["cpi_yoy_prev"]
    core, core0 = mac["core_yoy"], mac["core_yoy_prev"]
    un, un0 = mac["unemployment"], mac["unemployment_prev"]
    pay, pay3 = mac["payrolls_change"], mac["payrolls_avg3"]
    trend = lambda a, b: "上升" if a > b + 0.05 else "下降" if a < b - 0.05 else "持平"

    say("guiye", "各位好，我是龜爺。今天帶大家看美國最新的經濟數據。這些數字會影響聯準會的利率決策，也會牽動全球股市，包括台股。",
        cards.point_card("美國經濟數據解讀", [f"通膨：CPI {mac['month']}", f"就業：失業率、非農就業 {mac['unemployment_month']}",
                                          "這對股市代表什麼？"], PANEL_W))
    say("kongkong" if cpi > cpi0 + 0.05 else "duoduo",
        f"先看通膨。{mac['month']}美國 CPI 年增率 {cpi:.1f}%，上個月是 {cpi0:.1f}%，{trend(cpi, cpi0)}。",
        cards.history_chart(mac["cpi_hist"], "美國 CPI 年增率（%）", PANEL_W, target=2.0))
    say("guiye", "CPI 是消費者物價指數，簡單說就是東西變貴的速度。聯準會的目標是 2%，離目標越遠，降息就越難。")
    say("kongkong" if core > core0 + 0.05 else "duoduo",
        f"扣掉波動很大的食物和能源，核心 CPI 年增率是 {core:.1f}%，{trend(core, core0)}。核心通膨比較能看出物價的長期趨勢。",
        cards.big_card("核心 CPI 年增率", f"{core:.1f}%", f"上月 {core0:.1f}%　｜　聯準會目標 2%",
                       color=UP if core > 2.5 else DOWN, size=PANEL_W))
    good_jobs = pay > 100 and un <= un0
    say("duoduo" if good_jobs else "kongkong",
        f"接著看就業。{mac['unemployment_month']}非農就業{'增加' if pay >= 0 else '減少'} {abs(pay) * 1000:,.0f} 人，"
        f"近三個月平均每月 {pay3 * 1000:,.0f} 人；失業率 {un:.1f}%，上個月 {un0:.1f}%。",
        cards.big_card("美國就業市場", f"失業率 {un:.1f}%", f"非農就業 {'+' if pay >= 0 else ''}{pay * 1000:,.0f} 人",
                       color=DOWN if good_jobs else UP, size=PANEL_W, extra=[f"近三個月平均 {pay3 * 1000:,.0f} 人／月"]))
    say("guiye", "就業好，代表大家有收入、敢消費，經濟有撐；但如果就業太熱，通膨就不容易降下來，這就是聯準會的兩難。")

    bull, bear = [], []
    if cpi < cpi0 - 0.05:
        bull.append("通膨在降溫")
    elif cpi > cpi0 + 0.05:
        bear.append("通膨又往上")
    if cpi > 3:
        bear.append(f"通膨 {cpi:.1f}% 還是明顯高於目標")
    if good_jobs:
        bull.append("就業市場穩健")
    if un > un0 + 0.05:
        bear.append("失業率在上升")
    if "^TNX" in m:
        y = m["^TNX"].last
        (bear if y > 4.5 else bull).append(f"十年期殖利率 {y:.2f}%{'偏高' if y > 4.5 else '不算高'}")
    say("duoduo", f"我覺得整體來看還不錯：{'、'.join(bull)}，經濟沒有要衰退的樣子！" if bull
        else "這次的數據對多方比較不友善，我先觀察一下。",
        cards.point_card("多空看法", [f"多多：{'、'.join(bull) or '暫時沒有亮點'}",
                                     f"空空：{'、'.join(bear) or '暫時沒有大風險'}"], PANEL_W))
    say("kongkong", f"但我比較在意：{'、'.join(bear)}。這些都可能讓降息延後，股市的評價會受到壓力。" if bear
        else "這次的數據我也挑不太出毛病，不過市場常常是消息出來前就先反應了。")
    say("guiye", "經濟數據每個月都會更新，單一個月不代表趨勢。重要的是看方向有沒有改變。"
                 "以上只是數據整理，不是投資建議。我們下次見！")
    vis = [x["visual"] for x in segs if x.get("visual") is not None]
    tposts = [
        {"text": f"美國 CPI {cpi:.1f}%（{trend(cpi, cpi0)}），失業率 {un:.1f}% 👀\n這對股市代表什麼？\n\n"
                 f"▪️ CPI 年增 {cpi:.1f}%（上月 {cpi0:.1f}%）\n▪️ 核心 CPI {core:.1f}%（上月 {core0:.1f}%）\n"
                 f"▪️ 非農 {'+' if pay >= 0 else ''}{pay * 1000:,.0f} 人（3 個月平均 {pay3 * 1000:,.0f}）\n▪️ 失業率 {un:.1f}%（上月 {un0:.1f}%）\n\n"
                 f"你覺得降息會延後嗎？留言聊聊 👇\n\n#美股", "visuals": vis[1:3]},
        {"text": f"⚖️ 多空怎麼看\n\n🐂 多方：{'、'.join(bull) or '暫時沒有亮點'}\n🐻 空方：{'、'.join(bear) or '暫時沒有大風險'}\n"
                 "🐢 龜爺：單一個月不代表趨勢，重要的是方向有沒有改變。", "visuals": vis[-1:]},
        {"text": f"🎬 影片完整版：{{youtube_url}}\n\n⚠️ 資料整理，不構成投資建議。資料：美國勞工統計局", "visuals": []},
    ]
    return {
        "id": f"macro_{mac['month']}",
        "thread_posts": tposts, "label": f"美國經濟數據｜{mac['month']}", "segments": segs,
        "title": f"【經濟數據】美國 CPI {cpi:.1f}%、失業率 {un:.1f}%｜這對股市代表什麼？｜多空龜財經",
        "description": f"{mac['month']}美國經濟數據白話解讀：CPI、核心 CPI、非農就業、失業率，以及對股市的影響。\n\n資料來源：美國勞工統計局（BLS）、Yahoo Finance",
        "tags": ["CPI", "通膨", "非農", "失業率", "聯準會", "降息", "美股", "總體經濟", "財經"],
        "thumb": [(f"CPI {cpi:.1f}%", UP if cpi > cpi0 + 0.05 else DOWN if cpi < cpi0 - 0.05 else (255, 255, 255)), (f"失業率 {un:.1f}%", (255, 255, 255)), ("對股市代表什麼？", (255, 214, 120))],
        "thumb_who": "guiye", "tall": False,
        "thread": {"title": f"美國經濟數據｜{mac['month']}", "points": [f"CPI 年增率 {cpi:.1f}%（上月 {cpi0:.1f}%）",
                   f"核心 CPI {core:.1f}%（上月 {core0:.1f}%）", f"失業率 {un:.1f}%（上月 {un0:.1f}%）",
                   f"非農就業 {'+' if pay >= 0 else ''}{pay * 1000:,.0f} 人"], "tag": "美股", "ask": "你覺得聯準會接下來會怎麼做？留言聊聊 👇"},
    }


# ================================================================== 賺錢心經 Shorts
def load_lessons() -> list[dict]:
    return [json.loads(p.read_text("utf-8")) for p in sorted((ROOT / "lessons").glob("*.json"))]


def lesson(t: dict) -> dict:
    card = cards.point_card(t["card_title"], t["points"], PANEL_T)
    tposts = None
    if t.get("thread"):
        from yt_finance import calc
        vals: dict = {}
        for chap in t.get("long", {}).get("chapters", []):
            if "calc" in chap["card"]:
                vals.update(calc.CALCS[chap["card"]["calc"]](PANEL_W)[1])
        tt = t["thread"]
        tposts = [
            {"text": tt["hook"].format(**vals) + "\n\n" + "\n".join(f"▪️ {p}" for p in t["points"])
                     + "\n\n你有遇過這種狀況嗎？留言聊聊 👇\n\n#理財", "visuals": [card]},
            {"text": "\n\n".join(f"{EMOJI[w]} {NAMES[w]}：{x}" for w, x in t["lines"]), "visuals": []},
            {"text": ("" if any(tt["takeaway"][:8] in x for _, x in t["lines"]) else f"🐢 龜爺：{tt['takeaway']}\n\n")
                     + "🎬 影片：{youtube_url}\n\n⚠️ 理財觀念分享，不構成投資建議。", "visuals": []},
        ]
    segs = [{"who": who, "text": text, "visual": card if i == 0 else None, "anim": getattr(card, "anim", None) if i == 0 else None}
            for i, (who, text) in enumerate(t["lines"])]
    if t.get("long"):
        segs.append({"who": "guiye", "text": "想看實際算給你看的完整版，記得到頻道找「賺錢心經完整版」喔！", "visual": None, "video_only": True})
    return {
        "id": t["id"], "label": "賺錢心經", "segments": segs, "title": f"{t['title']} #Shorts",
        "description": t["title"] + "\n\n" + "\n".join(f"・{p}" for p in t["points"]) + "\n\n#理財 #投資 #賺錢 #Shorts",
        "tags": ["理財", "投資", "賺錢", "理財觀念", "存錢", "Shorts"],
        "thumb": [(t["card_title"][:8], (255, 255, 255))], "thumb_who": "guiye", "tall": True,
        "thread_posts": tposts,
        "thread": {"title": t["card_title"], "points": t["points"], "tag": "理財", "ask": "你有遇過這種狀況嗎？留言聊聊 👇"},
    }


def guide(t: dict) -> dict:
    """賺錢心經完整版（16:9，有章節）：觀念 → 實際算給你看（程式計算＋圖表）→ 常見誤區 → 今天就能做的事。"""
    from yt_finance import calc

    lg = t["long"]
    vals: dict = {}
    segs: list[dict] = []
    chaps: list[tuple[str, dict, object]] = []
    for chap in lg["chapters"]:
        spec = chap["card"]
        if "calc" in spec:
            img, v = calc.CALCS[spec["calc"]](PANEL_W)
            vals.update(v)
        else:
            img = cards.point_card(spec["points"]["title"], spec["points"]["points"], PANEL_W)
        chaps.append((chap["name"], spec, img))
        for i, (who, text) in enumerate(chap["lines"]):
            segs.append({"who": who, "text": text.format(**vals), "visual": img if i == 0 else None, "chapter": chap["name"],
                         "anim": getattr(img, "anim", None) if i == 0 else None})

    # Threads 專用文案：鉤子 → 每章重點條列 → 龜爺一句話＋影片連結
    tt = t["thread"]
    body = [(n, sp, im) for n, sp, im in chaps if n != "開場"]
    calc_img = next((im for _, sp, im in chaps if "calc" in sp), None)
    main = (tt["hook"].format(**vals) + "\n\n這串幫你整理：\n" + "\n".join(f"▪️ {n}" for n, _, _ in body)
            + "\n\n你現在做到哪一步了？留言聊聊 👇\n\n#理財")
    tposts = [{"text": main, "visuals": [calc_img or chaps[0][2]]}]
    for n, sp, im in body:
        bullets = [b.format(**vals) for b in tt["calc"]] if "calc" in sp else sp["points"]["points"]
        tposts.append({"text": f"📌 {n}\n\n" + "\n".join(f"▪️ {b}" for b in bullets), "visuals": [im]})
    # 短的相鄰章節合併成一則，串文不要拖太長
    merged = [tposts[0]]
    for p in tposts[1:]:
        last = merged[-1]
        if len(merged) > 1 and len(last["text"]) + len(p["text"]) <= 220:
            last["text"] += "\n\n" + p["text"]
            last["visuals"] += p["visuals"]
        else:
            merged.append(p)
    tposts = merged
    tposts.append({"text": f"🐢 龜爺：{tt['takeaway']}\n\n🎬 影片完整版：{{youtube_url}}\n\n⚠️ 理財觀念分享，不構成投資建議。", "visuals": []})
    points = "\n".join(f"・{p}" for p in t["points"])
    return {
        "id": f"guide_{t['id']}", "label": "賺錢心經完整版", "segments": segs, "title": lg["title"],
        "description": f"{t['card_title']}：{t['title']}\n\n重點整理：\n{points}\n\n"
                       "影片中的計算與圖表由程式依公式或公開歷史資料（Yahoo Finance）產生，假設條件標示於圖上，僅為示意。",
        "tags": ["理財", "投資", "賺錢", "理財觀念", "存錢", "複利", "ETF", "定期定額", "財經"],
        "thumb": [(t["card_title"][:10], (255, 255, 255)), ("實際算給你看", (255, 214, 120))], "thumb_who": "guiye", "tall": False,
        "thread_posts": tposts,
    }
