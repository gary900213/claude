"""三種節目的腳本產生器。全部由真實數據＋固定句型組成，不靠 AI 自由發揮，數字不會亂講。

- daily：每日盤勢（台股、法人、台積電、美股、利率匯率、比特幣、趨勢燈號）
- macro：美國經濟數據解讀（CPI、核心 CPI、就業）
- lesson：賺錢心經 Shorts（題庫在 lessons/*.json）
"""
from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path

from yt_finance import cards
from yt_finance.cards import DOWN, UP, color_of, fmt, pct
from yt_finance.data import Series
from yt_finance.render import TALL, WIDE

ROOT = Path(__file__).resolve().parent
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


def daily(m: dict[str, Series], inst: dict | None) -> dict:
    tw = m["^TWII"]
    rnd = random.Random(tw.date.toordinal())
    segs: list[dict] = []
    say = lambda who, text, visual=None: segs.append({"who": who, "text": text, "visual": visual})

    # 1. 開場＋總覽表
    rows = []
    for sym in ["^TWII", "2330.TW", "^GSPC", "^IXIC", "^SOX", "^TNX", "DX-Y.NYB", "TWD=X", "BTC-USD"]:
        if sym not in m:
            continue
        s = m[sym]
        if sym == "^TNX":
            bp = s.diff() * 100
            rows.append((s.name.replace("美國 10 年期公債殖利率", "美債 10 年殖利率"), f"{s.last:.2f}%", None,
                         f"{'▲' if bp > 0 else '▼'}{abs(bp):.0f} 基點"))
        else:
            rows.append((s.name, fmt(s.last, s.digits), s.change(), md(s.date)))
    overview = cards.table_card(f"市場總覽　{md(tw.date)}", rows, PANEL_W)
    say("guiye", rnd.choice([
        f"各位好，我是龜爺。今天來整理 {mdw(tw.date)} 的市場狀況，先看一下總覽。",
        f"大家好，龜爺來了。我們一起看看 {mdw(tw.date)} 各個市場的表現。",
    ]), overview)

    # 2. 台股
    c = tw.change()
    say(side(c), f"台股加權指數 {mdw(tw.date)} {move_word(c)} {abs(tw.diff()):,.0f} 點，"
                 f"{'漲' if c > 0 else '跌'}幅 {abs(c):.2f}%，收在 {tw.last:,.0f} 點{'！' if c > 0 else '。'}",
        cards.line_chart(tw, PANEL_W))
    w5 = tw.change(5)
    other = "kongkong" if c > 0 else "duoduo"
    say(other, f"拉長來看，最近五個交易日累計{up_down(w5)} {abs(w5):.1f}%。指數目前{rel(tw, 20)} 20 日均線、"
               f"{rel(tw, 60)} 60 日均線，技術面屬於「{tw.trend()}」格局。")

    # 3. 三大法人
    if inst:
        f, t, dlr = inst["foreign"], inst["trust"], inst["dealer"]
        bs = lambda x: f"{'買超' if x > 0 else '賣超'} {abs(x):,.1f} 億"
        card = cards.big_card(
            f"三大法人買賣超　{md(inst['date'])}", f"外資 {bs(f)}", f"投信 {bs(t)}　｜　自營商 {bs(dlr)}",
            color=color_of(f), size=PANEL_W, extra=[f"三大法人合計 {bs(inst['total'])}"],
        )
        when = "" if inst["date"] == tw.date else f"最新公布的 {md(inst['date'])} 資料，"
        say(side(f), f"籌碼面，{when}外資{bs(f)}元，投信{bs(t)}元，自營商{bs(dlr)}元，三大法人合計{bs(inst['total'])}元。", card)
        if abs(f) >= 200:
            say("guiye", f"外資單日{'買' if f > 0 else '賣'}超超過兩百億，金額不算小，可以留意接下來幾天是不是會延續。")
        elif (f > 0) != (t > 0):
            say("guiye", "外資跟投信今天方向相反，代表法人之間的看法也有分歧，不用急著下結論。")

    # 4. 台積電
    if "2330.TW" in m:
        s = m["2330.TW"]
        c2 = s.change()
        say(side(c2), f"權值股台積電{move_word(c2)} {abs(c2):.2f}%，收在 {s.last:,.0f} 元。"
                      f"台積電占大盤權重很高，它的走勢常常決定台股的方向。", cards.line_chart(s, PANEL_W))

    # 5. 美股
    us = [m[k] for k in ("^GSPC", "^IXIC", "^DJI", "^SOX") if k in m]
    if us:
        spx = us[0]
        tbl = cards.table_card(f"美股　{md(spx.date)}", [(s.name, fmt(s.last, s.digits), s.change(), "") for s in us], PANEL_W)
        names = "、".join(f"{s.name}{up_down(s.change())} {abs(s.change()):.2f}%" for s in us[:3])
        say(side(spx.change()), f"美股方面，{mdw(spx.date)} {names}。", tbl)
        if "^SOX" in m:
            sox = m["^SOX"]
            say(side(sox.change()), f"跟台股連動最緊的費城半導體指數{move_word(sox.change())} {abs(sox.change()):.2f}%，"
                                    f"近五天累計{up_down(sox.change(5))} {abs(sox.change(5)):.1f}%。")

    # 6. 利率與匯率
    if "^TNX" in m:
        tnx = m["^TNX"]
        bp = tnx.diff() * 100
        extra = []
        if "DX-Y.NYB" in m:
            extra.append(f"美元指數 {m['DX-Y.NYB'].last:.2f}")
        if "TWD=X" in m:
            extra.append(f"美元兌台幣 {m['TWD=X'].last:.2f}")
        card = cards.big_card("美國 10 年期公債殖利率", f"{tnx.last:.2f}%",
                              f"單日{'上升' if bp > 0 else '下降'} {abs(bp):.0f} 個基點", color=UP if bp > 0 else DOWN,
                              size=PANEL_W, extra=["　｜　".join(extra)] if extra else None)
        if bp > 0:
            say("kongkong", f"要注意的是，美國十年期公債殖利率上升 {abs(bp):.0f} 個基點，來到 {tnx.last:.2f}%。"
                            "殖利率走高代表資金成本變貴，對高本益比的科技股比較不利。", card)
        else:
            say("duoduo", f"好消息是，美國十年期公債殖利率下降 {abs(bp):.0f} 個基點，來到 {tnx.last:.2f}%。"
                          "資金成本降低，對股市的評價比較友善。", card)
        if "TWD=X" in m:
            fx = m["TWD=X"]
            twd_up = fx.change(5) < 0  # 美元兌台幣下跌 = 台幣升值
            say("guiye", f"匯率方面，美元兌台幣 {fx.last:.2f}，近五天台幣{'升值' if twd_up else '貶值'}。"
                         f"台幣{'升值時，通常代表外資資金在流入' if twd_up else '貶值時，常常反映外資資金在流出'}，可以當作輔助觀察。")

    # 7. 比特幣
    if "BTC-USD" in m:
        b = m["BTC-USD"]
        say(side(b.change()), f"加密貨幣方面，比特幣最新報 {b.last:,.0f} 美元，一天{up_down(b.change())} {abs(b.change()):.1f}%，"
                              f"近二十天累計{up_down(b.change(20))} {abs(b.change(20)):.1f}%。", cards.line_chart(b, PANEL_W))

    # 8. 趨勢燈號＋多空辯論
    watch = [m[k] for k in ("^TWII", "2330.TW", "^GSPC", "^IXIC", "^SOX", "BTC-USD") if k in m]
    tbl = cards.table_card("趨勢燈號（收盤價 vs 20、60 日均線）",
                           [(s.name, s.trend(), s.change(20), "近 20 日") for s in watch], PANEL_W)
    bulls = [s.name for s in watch if s.trend() == "多頭"]
    bears = [s.name for s in watch if s.trend() == "空頭"]
    say("duoduo", (f"我整理了一下趨勢燈號，{'、'.join(bulls)}目前是多頭排列，代表中期趨勢還在往上！" if bulls
                   else "老實說，今天的趨勢燈號裡沒有一個是完整的多頭排列，我先保守一點。"), tbl)
    say("kongkong", (f"但是{'、'.join(bears)}已經跌破兩條均線，屬於空頭排列，追價之前要多想一下。" if bears
                     else "目前沒有市場是空頭排列，不過漲多了也要小心回檔，記得控制部位。"))
    # 9. 結尾
    say("guiye", rnd.choice(CLOSINGS) + "以上只是數據整理，不是投資建議，買賣前一定要自己做功課。我們下次見！")

    f_txt = ""
    if inst and inst["date"] == tw.date:
        f_txt = f"外資{'買' if inst['foreign'] > 0 else '賣'}超{abs(inst['foreign']):.0f}億"
    spx_txt = f"美股{up_down(m['^GSPC'].change())}{abs(m['^GSPC'].change()):.1f}%" if "^GSPC" in m else ""
    head = "　".join(x for x in (f"台股{up_down(c)}{abs(tw.diff()):,.0f}點", f_txt, spx_txt) if x)
    title = f"【{md(tw.date)} 盤勢】{head}｜多空龜財經"
    desc_rows = "\n".join(f"・{r[0]}：{r[1]}　{pct(r[2]) if r[2] is not None else r[3]}" for r in rows)
    desc = f"{mdw(tw.date)} 盤勢整理：台股、三大法人、台積電、美股、美債殖利率、匯率、比特幣一次看。\n\n{desc_rows}\n\n資料來源：Yahoo Finance、臺灣證券交易所"
    thumb = [(f"台股 {pct(c)}", color_of(c)), (f_txt or f"{tw.last:,.0f} 點", (255, 255, 255)), (f"{md(tw.date)} 盤勢整理", (255, 214, 120))]
    return {
        "id": f"daily_{tw.date.isoformat()}", "label": f"{mdw(tw.date)} 盤勢整理", "segments": segs, "title": title,
        "description": desc, "tags": ["台股", "美股", "盤勢", "外資", "台積電", "比特幣", "財經", "投資", "股市"],
        "thumb": thumb, "thumb_who": side(c), "tall": False,
    }


# ================================================================== 經濟數據
def macro(mac: dict, m: dict[str, Series]) -> dict:
    segs: list[dict] = []
    say = lambda who, text, visual=None: segs.append({"who": who, "text": text, "visual": visual})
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
    return {
        "id": f"macro_{mac['month']}", "label": f"美國經濟數據｜{mac['month']}", "segments": segs,
        "title": f"【經濟數據】美國 CPI {cpi:.1f}%、失業率 {un:.1f}%｜這對股市代表什麼？｜多空龜財經",
        "description": f"{mac['month']}美國經濟數據白話解讀：CPI、核心 CPI、非農就業、失業率，以及對股市的影響。\n\n資料來源：美國勞工統計局（BLS）、Yahoo Finance",
        "tags": ["CPI", "通膨", "非農", "失業率", "聯準會", "降息", "美股", "總體經濟", "財經"],
        "thumb": [(f"CPI {cpi:.1f}%", UP if cpi > cpi0 + 0.05 else DOWN if cpi < cpi0 - 0.05 else (255, 255, 255)), (f"失業率 {un:.1f}%", (255, 255, 255)), ("對股市代表什麼？", (255, 214, 120))],
        "thumb_who": "guiye", "tall": False,
    }


# ================================================================== 賺錢心經 Shorts
def load_lessons() -> list[dict]:
    return [json.loads(p.read_text("utf-8")) for p in sorted((ROOT / "lessons").glob("*.json"))]


def lesson(t: dict) -> dict:
    card = cards.point_card(t["card_title"], t["points"], PANEL_T)
    segs = [{"who": who, "text": text, "visual": card if i == 0 else None} for i, (who, text) in enumerate(t["lines"])]
    return {
        "id": t["id"], "label": "賺錢心經", "segments": segs, "title": f"{t['title']} #Shorts",
        "description": t["title"] + "\n\n" + "\n".join(f"・{p}" for p in t["points"]) + "\n\n#理財 #投資 #賺錢 #Shorts",
        "tags": ["理財", "投資", "賺錢", "理財觀念", "存錢", "Shorts"],
        "thumb": [(t["card_title"][:8], (255, 255, 255))], "thumb_who": "guiye", "tall": True,
    }
