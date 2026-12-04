"""每日盤勢（詳細版）。

章節：開場重點 → 台股大盤（量能、漲跌家數、技術位置）→ 類股 → 籌碼（法人、融資）
→ 台積電（含 ADR 溢價）→ 美股（指數、七巨頭、VIX）→ 利率匯率 → 原物料與比特幣
→ 多空總結 → 明日觀察。

所有句子都由數據＋判斷規則組成；只描述「現在的狀態」，不預測漲跌。
"""
from __future__ import annotations

import datetime as dt
import random

from yt_finance import cards
from yt_finance.cards import DOWN, UP, color_of, fmt, pct
from yt_finance.data import MEGACAPS, Series
from yt_finance.episodes import CLOSINGS, PANEL_W, md, mdw, move_word, side, up_down

WHITE = (255, 255, 255)
GOLD = (255, 214, 120)


def _bs(x: float) -> str:
    return f"{'買超' if x > 0 else '賣超'} {abs(x):,.1f} 億"


def daily(m: dict[str, Series], inst: dict | None, breadth: dict | None,
          turnover: list[tuple[dt.date, float]], margin: dict | None) -> dict:
    tw = m["^TWII"]
    rnd = random.Random(tw.date.toordinal())
    segs: list[dict] = []
    chapter = [""]

    def say(who: str, text: str, visual=None):
        segs.append({"who": who, "text": text, "visual": visual, "chapter": chapter[0], "anim": getattr(visual, "anim", None)})

    def ch(name: str):
        chapter[0] = name

    bull: list[str] = []  # 多方理由
    bear: list[str] = []  # 空方理由
    c = tw.change()
    same_day = lambda d: d is not None and d == tw.date
    if breadth and not same_day(breadth.get("date")):
        breadth = None
    if margin and not same_day(margin.get("date")):
        margin = None
    if turnover and turnover[-1][0] != tw.date:
        turnover = []

    # ---------- 先算好各種數字，開場重點要用
    vol_ratio = None
    if len(turnover) >= 21:
        today_amt = turnover[-1][1]
        avg20 = sum(x[1] for x in turnover[-21:-1]) / 20
        vol_ratio = today_amt / avg20
    hi = max(tw.closes[-250:])
    lo = min(tw.closes[-250:])
    highlights = [f"台股{move_word(c)} {abs(c):.2f}%，收 {tw.last:,.0f} 點"]
    if inst:
        highlights.append(f"外資{_bs(inst['foreign'])}" + (f"，連續 {inst['foreign_streak']} 天" if inst["foreign_streak"] >= 3 else ""))
    if "^SOX" in m:
        highlights.append(f"費城半導體{move_word(m['^SOX'].change())} {abs(m['^SOX'].change()):.2f}%")
    if "^VIX" in m:
        highlights.append(f"VIX 恐慌指數 {m['^VIX'].last:.1f}")

    # ================= 開場
    ch("開場")
    say("guiye", rnd.choice([
        f"各位好，我是龜爺。今天整理 {mdw(tw.date)} 的市場，先看四個重點。",
        f"大家好，龜爺來了。{mdw(tw.date)} 的盤勢，先用四句話帶大家抓重點。",
    ]), cards.point_card(f"{md(tw.date)} 今日重點", highlights, PANEL_W))

    # ================= 台股大盤
    ch("台股大盤")
    say(side(c), f"台股加權指數{move_word(c)} {abs(tw.diff()):,.0f} 點，{'漲' if c > 0 else '跌'}幅 {abs(c):.2f}%，"
                 f"收在 {tw.last:,.0f} 點{'！' if c > 0 else '。'}", cards.line_chart(tw, PANEL_W))
    (bull if c > 0 else bear).append(f"台股{move_word(c)} {abs(c):.1f}%")
    w5 = tw.change(5)
    say("guiye" if abs(w5) < 1 else side(w5), f"拉長到一週來看，最近五個交易日累計{up_down(w5)} {abs(w5):.1f}%。")

    if vol_ratio is not None:
        amt = turnover[-1][1]
        if c > 0 and vol_ratio >= 1.1:
            who, note = "duoduo", "價漲量增，代表買盤有跟上，這是比較健康的上漲。"
            bull.append("價漲量增")
        elif c > 0:
            who, note = "kongkong", "價漲但量沒有放大，追價的力道比較普通，要看接下來量能能不能跟上。"
        elif vol_ratio >= 1.1:
            who, note = "kongkong", "價跌量增，代表賣壓比較重，要特別留意。"
            bear.append("價跌量增，賣壓較重")
        else:
            who, note = "duoduo", "雖然下跌，但成交量縮小，代表恐慌性賣壓不算大。"
        bars = [(d.strftime("%m/%d"), v) for d, v in turnover[-20:]]
        say(who, f"成交金額 {amt:,.0f} 億元，是近二十日平均的 {vol_ratio:.2f} 倍。{note}",
            cards.bar_series(bars, "上市成交金額（億元）　近 20 個交易日", PANEL_W, unit="億"))

    if breadth and "up" in breadth:
        up, dn = breadth["up"], breadth.get("down", 0)
        card = cards.big_card("上市股票漲跌家數", f"上漲 {up}　下跌 {dn}",
                              f"漲停 {breadth.get('up_limit', 0)} 家　｜　跌停 {breadth.get('down_limit', 0)} 家　｜　持平 {breadth.get('flat', 0)} 家",
                              color=color_of(up - dn), size=PANEL_W)
        if c > 0 and dn > up:
            say("kongkong", f"不過注意，上漲 {up} 家、下跌 {dn} 家，指數漲但下跌的股票反而比較多。"
                            "代表主要是權值股在撐指數，漲勢沒有很全面。", card)
            bear.append("指數漲但多數個股下跌")
        elif c < 0 and up > dn:
            say("duoduo", f"雖然指數下跌，但上漲 {up} 家、下跌 {dn} 家，多數股票其實是漲的，跌的主要是權值股。", card)
            bull.append("多數個股上漲")
        else:
            say(side(up - dn), f"個股方面，上漲 {up} 家、下跌 {dn} 家，"
                               f"{'漲勢相當全面' if up > dn * 1.5 else '跌勢相當全面' if dn > up * 1.5 else '漲跌家數差不多'}。", card)
            (bull if up > dn else bear).append("上漲家數多於下跌" if up > dn else "下跌家數多於上漲")

    ma20, ma60 = tw.ma(20), tw.ma(60)
    d20, d60 = (tw.last / ma20 - 1) * 100, (tw.last / ma60 - 1) * 100
    tech = cards.table_card("台股技術面關鍵位置", [
        ("收盤", fmt(tw.last, 0), None, ""),
        ("20 日均線", fmt(ma20, 0), d20, "收盤距離"),
        ("60 日均線", fmt(ma60, 0), d60, "收盤距離"),
        ("一年最高收盤", fmt(hi, 0), (tw.last / hi - 1) * 100, "收盤距離"),
        ("一年最低收盤", fmt(lo, 0), (tw.last / lo - 1) * 100, "收盤距離"),
    ], PANEL_W)
    say("guiye", f"技術面上，20 日均線在 {ma20:,.0f} 點，60 日均線在 {ma60:,.0f} 點。"
                 f"收盤在 20 日線{'上方' if d20 > 0 else '下方'} {abs(d20):.1f}%、60 日線{'上方' if d60 > 0 else '下方'} {abs(d60):.1f}%，"
                 f"目前屬於「{tw.trend()}」格局。", tech)
    {"多頭": bull, "空頭": bear}.get(tw.trend(), []).append(f"台股技術面{tw.trend()}")
    gap_hi = (hi / tw.last - 1) * 100
    if gap_hi < 0.5:
        say("duoduo", "而且收盤就在一年來的最高點附近，創新高的股票通常代表市場很強！")
    else:
        say("kongkong" if gap_hi > 10 else "duoduo",
            f"跟一年來的最高收盤 {hi:,.0f} 點相比，還差 {gap_hi:.1f}%"
            f"{'，離高點還有一段距離。' if gap_hi > 10 else '，距離高點不遠了。'}")

    # ================= 類股
    if breadth and breadth.get("sectors"):
        ch("類股表現")
        sec = breadth["sectors"]
        top, bot = sec[:3], sec[-3:][::-1]
        show = sec[:5] + sec[-5:] if len(sec) > 10 else sec
        say("duoduo", "類股方面，表現最強的是" + "、".join(f"{n}{up_down(p)} {abs(p):.2f}%" for n, p in top) + "。",
            cards.hbar([(n, p) for n, p in show], "類股漲跌幅　最強 5 名與最弱 5 名", PANEL_W))
        say("kongkong", "最弱的是" + "、".join(f"{n}{up_down(p)} {abs(p):.2f}%" for n, p in bot) + "。")
        n_up = sum(1 for _, p in sec if p > 0)
        ratio = n_up / len(sec)
        if ratio >= 0.75:
            note = "幾乎是全面上漲，市場氣氛相當好。"
        elif ratio <= 0.25:
            note = "幾乎是全面下跌，市場氣氛偏保守。"
        elif c > 0 and ratio < 0.5:
            note = "指數漲，但上漲的類股不到一半，資金集中在少數族群。"
        else:
            note = "漲跌互見，資金在不同族群之間輪動。"
        say("guiye", f"全部 {len(sec)} 個類股裡，有 {n_up} 個上漲、{len(sec) - n_up} 個下跌，{note}")

    # ================= 籌碼
    if inst or margin:
        ch("籌碼動向")
    if inst:
        f, t, dl = inst["foreign"], inst["trust"], inst["dealer"]
        when = "" if inst["date"] == tw.date else f"最新公布的 {md(inst['date'])} 資料，"
        card = cards.big_card(f"三大法人買賣超　{md(inst['date'])}", f"外資 {_bs(f)}", f"投信 {_bs(t)}　｜　自營商 {_bs(dl)}",
                              color=color_of(f), size=PANEL_W,
                              extra=[f"三大法人合計 {_bs(inst['total'])}", f"外資近 {inst['days']} 日合計 {_bs(inst['foreign_5d'])}"])
        say(side(f), f"籌碼面，{when}外資{_bs(f)}元，投信{_bs(t)}元，自營商{_bs(dl)}元，三大法人合計{_bs(inst['total'])}元。", card)
        st = inst["foreign_streak"]
        if st >= 3:
            word = "買" if f > 0 else "賣"
            say(side(f), f"要注意，外資已經{'至少' if st >= inst['days'] else ''}連續 {st} 天{word}超，"
                         f"近 {inst['days']} 個交易日合計{_bs(inst['foreign_5d'])}元，方向相當一致。")
            (bull if f > 0 else bear).append(f"外資連 {st} {word}")
        else:
            (bull if f > 0 else bear).append(f"外資{_bs(f)}")
        if (f > 0) != (t > 0) and abs(t) > 10:
            say("guiye", f"外資跟投信方向相反，投信{_bs(t)}元。投信代表國內的基金公司，兩邊看法不一樣，短線方向就比較不明確。")
    if margin:
        mc = margin["change"]
        card = cards.big_card(f"融資餘額　{md(margin['date'])}", f"{margin['balance']:,.0f} 億",
                              f"單日{'增加' if mc > 0 else '減少'} {abs(mc):,.1f} 億", color=UP if mc > 0 else DOWN, size=PANEL_W,
                              extra=["融資 = 投資人向券商借錢買股票，常被視為散戶的槓桿指標"])
        if mc < 0 and c > 0:
            note, who = "指數上漲、融資卻減少，代表籌碼比較安定，散戶沒有追高。", "duoduo"
            bull.append("融資減少、籌碼安定")
        elif mc > 0 and c < 0:
            note, who = "指數下跌、融資反而增加，代表有散戶借錢接刀，萬一繼續跌，可能出現斷頭賣壓。", "kongkong"
            bear.append("下跌時融資增加")
        elif mc > 0:
            note, who = "融資跟著指數增加，散戶情緒偏積極，要留意不要過熱。", "kongkong"
        else:
            note, who = "融資跟著指數減少，散戶在降低槓桿。", "guiye"
        say(who, f"融資餘額 {margin['balance']:,.0f} 億元，單日{'增加' if mc > 0 else '減少'} {abs(mc):,.1f} 億元。{note}", card)

    # ================= 台積電
    if "2330.TW" in m:
        ch("台積電")
        s = m["2330.TW"]
        c2 = s.change()
        say(side(c2), f"權值王台積電{move_word(c2)} {abs(c2):.2f}%，收在 {s.last:,.0f} 元，近五天累計{up_down(s.change(5))} {abs(s.change(5)):.1f}%。"
                      "台積電占大盤權重大約三成以上，它的走勢常常決定台股的方向。", cards.line_chart(s, PANEL_W))
        if "TSM" in m and "TWD=X" in m and m["TSM"].date >= s.date:  # ADR 要是台股收盤之後的價格才有比較意義
            adr = m["TSM"]
            prem = (adr.last / 5 * m["TWD=X"].last / s.last - 1) * 100
            say("guiye", f"美國掛牌的台積電 ADR 收 {adr.last:.2f} 美元，{up_down(adr.change())} {abs(adr.change()):.2f}%。"
                         f"換算成台幣，比台股的台積電{'貴' if prem > 0 else '便宜'} {abs(prem):.1f}%，這就是 ADR {'溢價' if prem > 0 else '折價'}。"
                         f"{'溢價越高，代表外國投資人越看好。' if prem > 15 else ''}",
                cards.big_card("台積電 ADR 溢價", f"{prem:+.1f}%", f"ADR {adr.last:.2f} 美元（1 ADR = 5 股）　｜　台股 {s.last:,.0f} 元",
                               color=color_of(prem), size=PANEL_W, extra=[f"匯率 {m['TWD=X'].last:.2f}　｜　ADR 日期 {md(adr.date)}"]))

    # ================= 美股
    us = [m[k] for k in ("^GSPC", "^IXIC", "^DJI", "^SOX") if k in m]
    if us:
        ch("美股")
        spx = us[0]
        tbl = cards.table_card(f"美股四大指數　{md(spx.date)}",
                               [(s.name, fmt(s.last, s.digits), s.change(), f"5 日 {s.change(5):+.1f}%") for s in us], PANEL_W)
        say(side(spx.change()), f"美股 {mdw(spx.date)}，" + "、".join(f"{s.name}{up_down(s.change())} {abs(s.change()):.2f}%" for s in us[:3]) + "。", tbl)
        if "^SOX" in m:
            sox = m["^SOX"]
            say(side(sox.change()), f"跟台股連動最緊的費城半導體指數{move_word(sox.change())} {abs(sox.change()):.2f}%，"
                                    f"近五天累計{up_down(sox.change(5))} {abs(sox.change(5)):.1f}%。")
            (bull if sox.change() > 0 else bear).append(f"費半{move_word(sox.change())}")
        mega = [m[k] for k in MEGACAPS if k in m]
        if mega:
            mega.sort(key=lambda s: -s.change())
            n_up = sum(1 for s in mega if s.change() > 0)
            worst = "漲幅最小" if mega[-1].change() > 0 else "最弱"
            count = "七家全部上漲" if n_up == len(mega) else "七家全部下跌" if n_up == 0 else f"七家裡有 {n_up} 家上漲"
            say("guiye", f"科技巨頭方面，表現最好的是{mega[0].name}{up_down(mega[0].change())} {abs(mega[0].change()):.2f}%，"
                         f"{worst}的是{mega[-1].name}{up_down(mega[-1].change())} {abs(mega[-1].change()):.2f}%，{count}。",
                cards.table_card("科技七巨頭", [(s.name, fmt(s.last, 2), s.change(), f"5 日 {s.change(5):+.1f}%") for s in mega], PANEL_W))
        if "^VIX" in m:
            v = m["^VIX"].last
            mood = "非常樂觀，反而要小心過度自滿" if v < 13 else "樂觀" if v < 17 else "正常" if v < 22 else "偏緊張" if v < 30 else "恐慌"
            say("kongkong" if v >= 22 else "duoduo",
                f"VIX 恐慌指數 {v:.1f}，{up_down(m['^VIX'].diff(), '上升', '下降')} {abs(m['^VIX'].diff()):.1f} 點，市場情緒屬於「{mood}」。"
                "VIX 越高，代表大家越害怕。",
                cards.big_card("VIX 恐慌指數", f"{v:.1f}", f"情緒：{mood}", color=UP if v >= 22 else DOWN, size=PANEL_W,
                               extra=["13 以下過度樂觀　｜　17～22 正常　｜　30 以上恐慌"]))
            if v >= 22:
                bear.append(f"VIX {v:.0f} 偏高")
            elif v < 17:
                bull.append(f"VIX {v:.0f} 情緒穩定")

    # ================= 利率匯率
    if "^TNX" in m:
        ch("利率與匯率")
        tnx = m["^TNX"]
        bp = tnx.diff() * 100
        extra = [x for x in (f"美元指數 {m['DX-Y.NYB'].last:.2f}" if "DX-Y.NYB" in m else "",
                             f"美元兌台幣 {m['TWD=X'].last:.2f}" if "TWD=X" in m else "") if x]
        card = cards.big_card("美國 10 年期公債殖利率", f"{tnx.last:.2f}%", f"單日{'上升' if bp > 0 else '下降'} {abs(bp):.0f} 個基點",
                              color=UP if bp > 0 else DOWN, size=PANEL_W, extra=["　｜　".join(extra)] if extra else None)
        if bp > 0:
            say("kongkong", f"美國十年期公債殖利率上升 {abs(bp):.0f} 個基點，來到 {tnx.last:.2f}%。"
                            "殖利率是資金的成本，殖利率走高，對本益比高的科技股比較不利。", card)
        else:
            say("duoduo", f"美國十年期公債殖利率下降 {abs(bp):.0f} 個基點，來到 {tnx.last:.2f}%。資金成本降低，對股市的評價比較友善。", card)
        if tnx.last >= 4.5:
            bear.append(f"美債殖利率 {tnx.last:.2f}% 偏高")
        if "TWD=X" in m:
            fx = m["TWD=X"]
            twd_up = fx.change(5) < 0
            say("guiye", f"匯率方面，美元兌台幣 {fx.last:.2f}，近五天台幣{'升值' if twd_up else '貶值'} {abs(fx.change(5)):.2f}%。"
                         f"{'台幣升值，通常代表外資資金在流入。' if twd_up else '台幣貶值，常常反映外資資金在流出。'}")
            (bull if twd_up else bear).append(f"台幣{'升值' if twd_up else '貶值'}")

    # ================= 原物料與加密貨幣
    comm = [m[k] for k in ("GC=F", "CL=F", "BTC-USD") if k in m]
    if comm:
        ch("原物料與比特幣")
        say("guiye", "原物料和加密貨幣方面，" + "，".join(f"{s.name} {fmt(s.last, s.digits)} 美元、{up_down(s.change())} {abs(s.change()):.2f}%" for s in comm) + "。",
            cards.table_card("原物料與加密貨幣", [(s.name, fmt(s.last, s.digits), s.change(), f"20 日 {s.change(20):+.1f}%") for s in comm], PANEL_W))
        if "CL=F" in m and abs(m["CL=F"].change()) >= 2:
            say("kongkong" if m["CL=F"].change() > 0 else "duoduo",
                f"油價變動比較大，{up_down(m['CL=F'].change())}了 {abs(m['CL=F'].change()):.1f}%。油價會影響通膨，也會影響航運、塑化這些類股。")
        if "BTC-USD" in m:
            b = m["BTC-USD"]
            say(side(b.change(20)), f"比特幣近二十天累計{up_down(b.change(20))} {abs(b.change(20)):.1f}%，技術面是「{b.trend()}」。", cards.line_chart(b, PANEL_W))

    # ================= 多空總結
    ch("多空總結")
    watch = [m[k] for k in ("^TWII", "2330.TW", "^GSPC", "^IXIC", "^SOX", "BTC-USD") if k in m]
    say("guiye", "最後，我們把今天的多空訊號整理一下。先看各市場的趨勢燈號。",
        cards.table_card("趨勢燈號（收盤價 vs 20、60 日均線）", [(s.name, s.trend(), s.change(20), "近 20 日") for s in watch], PANEL_W))
    summary = cards.point_card("今日多空訊號", [f"多方：{'、'.join(bull[:5]) or '暫時沒有'}", f"空方：{'、'.join(bear[:5]) or '暫時沒有'}"], PANEL_W)
    lst = lambda xs: "、".join(xs[:4]) + ("等等" if len(xs) > 4 else "")
    say("duoduo", f"我整理了 {len(bull)} 個偏多的訊號，包括{lst(bull)}。" if bull else "老實說，今天我找不太到偏多的訊號。", summary)
    say("kongkong", f"我這邊有 {len(bear)} 個偏空的訊號，包括{lst(bear)}。" if bear else "今天我也挑不太出明顯的風險。")
    if len(bull) > len(bear) + 2:
        verdict = "今天的訊號整體偏多，不過多頭的時候更要記得控制部位。"
    elif len(bear) > len(bull) + 2:
        verdict = "今天的訊號整體偏空，不代表一定會跌，但可以保守一點、留點現金。"
    else:
        verdict = "多空訊號差不多，市場在拉鋸，耐心觀察比急著出手重要。"
    say("guiye", verdict)

    # ================= 明日觀察
    ch("明日觀察")
    lvl = lambda name, v: f"{name} {v:,.0f} 點能否{'守住' if tw.last > v else '突破'}"
    watch_pts = [f"台股{lvl('20 日均線', ma20)}、{lvl('60 日均線', ma60)}"]
    if inst:
        watch_pts.append(f"外資是否延續{'買' if inst['foreign'] > 0 else '賣'}超")
    if "^SOX" in m:
        watch_pts.append("費城半導體與輝達的走勢")
    if "^TNX" in m:
        watch_pts.append(f"美債殖利率是否站穩 {m['^TNX'].last:.1f}%")
    say("guiye", "接下來可以觀察幾個地方：" + "；".join(watch_pts) + "。", cards.point_card("明日觀察重點", watch_pts, PANEL_W))
    say("guiye", rnd.choice(CLOSINGS) + "以上只是數據整理，不是投資建議，買賣前一定要自己做功課。我們下次見！")

    # ---------- Threads 貼文專用文案（精簡條列，不照搬口語稿）
    thread_posts = _thread_posts(locals())

    # ---------- 標題、說明、縮圖
    parts = [f"台股{move_word(c)}{abs(tw.diff()):,.0f}點"]
    if inst and inst["date"] == tw.date:
        st = inst["foreign_streak"]
        parts.append(f"外資連{st}{'買' if inst['foreign'] > 0 else '賣'}" if st >= 3 else f"外資{'買' if inst['foreign'] > 0 else '賣'}超{abs(inst['foreign']):.0f}億")
    if "^SOX" in m:
        parts.append(f"費半{pct(m['^SOX'].change()).replace('▲', '+').replace('▼', '-')}")
    title = f"【{md(tw.date)} 盤勢】{'　'.join(parts)}｜多空龜財經"
    lines = "\n".join(f"・{h}" for h in highlights)
    desc = (f"{mdw(tw.date)} 盤勢詳細整理：台股大盤、量能、漲跌家數、類股、三大法人、融資、台積電與 ADR、美股與科技七巨頭、"
            f"VIX、美債殖利率、匯率、黃金原油、比特幣，以及多空訊號總結。\n\n今日重點：\n{lines}\n\n"
            f"多方訊號：{'、'.join(bull) or '無'}\n空方訊號：{'、'.join(bear) or '無'}\n\n資料來源：Yahoo Finance、臺灣證券交易所")
    thumb = [(f"台股 {pct(c)}", color_of(c)), (parts[1] if len(parts) > 1 else f"{tw.last:,.0f} 點", WHITE), (f"{md(tw.date)} 盤勢整理", GOLD)]
    return {
        "id": f"daily_{tw.date.isoformat()}", "label": f"{md(tw.date)} 盤勢", "segments": segs, "title": title,
        "description": desc, "tags": ["台股", "美股", "盤勢", "外資", "台積電", "類股", "融資", "VIX", "比特幣", "財經", "投資", "股市"],
        "thumb": thumb, "thumb_who": side(c), "tall": False,
        "thread_posts": thread_posts,
        "thread": {"title": f"{mdw(tw.date)} 盤勢重點", "points": highlights + [f"多方訊號 {len(bull)} 個、空方訊號 {len(bear)} 個"],
                   "tag": "台股", "ask": "今天的訊號裡，你最在意哪一個？留言聊聊 👇", "skip_first_chapter": True},
    }


# ================================================================== Threads 專用文案
def sp(x: float, d: int = 2) -> str:
    """帶正負號的百分比：+4.61%／-0.84%。"""
    return f"{x:+.{d}f}%"


ASKS = [
    "你今天是加碼、減碼，還是觀望？留言聊聊 👇",
    "今天哪個數字最讓你意外？留言聊聊 👇",
    "你比較認同多多牛還是空空熊？留言告訴我 👇",
]


def _thread_posts(v: dict) -> list[dict]:
    """用 daily() 算好的數字，組出 6 則 Threads 貼文：主文 → 台股 → 籌碼與台積電 → 美股與總經 → 多空總結 → 影片連結。"""
    m, tw, c, segs = v["m"], v["tw"], v["c"], v["segs"]
    inst, margin, breadth = v["inst"], v["margin"], v["breadth"]
    bull, bear, rnd = v["bull"], v["bear"], v["rnd"]

    def visuals(*chapters):
        return [s["visual"] for s in segs if s.get("visual") is not None and s["chapter"] in chapters]

    # ---- 主文：鉤子
    emoji = "🔥" if c >= 1.5 else "📈" if c > 0 else "🥶" if c <= -1.5 else "📉"
    head = f"台股{move_word(c)} {abs(tw.diff()):,.0f} 點 {emoji}"
    twist = ""
    others = lambda xs: [x for x in xs if not x.startswith("台股")]
    if c > 0 and others(bear):
        twist = f"但空空熊提醒：{others(bear)[0]} 👀"
    elif c < 0 and others(bull):
        twist = f"不過多多牛看到亮點：{others(bull)[0]} 👀"
    key = [f"收 {tw.last:,.0f} 點（{sp(c)}）"]
    if inst:
        key.append(f"外資{_bs(inst['foreign'])}" + (f"，連 {inst['foreign_streak']} {'買' if inst['foreign'] > 0 else '賣'}" if inst["foreign_streak"] >= 3 else ""))
    if "^SOX" in m:
        key.append(f"費半 {sp(m['^SOX'].change())}")
    if "^VIX" in m:
        key.append(f"VIX {m['^VIX'].last:.1f}")
    main = f"{head}\n{twist}\n\n" + "\n".join(f"▪️ {k}" for k in key) + f"\n\n{md(tw.date)} 盤勢重點整理在串文裡 🧵\n{rnd.choice(ASKS)}\n\n#台股"
    posts = [{"text": main, "visuals": visuals("台股大盤")[:1]}]

    # ---- 台股
    lines = [f"▪️ 收 {tw.last:,.0f} 點，{'漲' if c > 0 else '跌'} {abs(tw.diff()):,.0f} 點（{sp(c)}）",
             f"▪️ 近 5 日 {sp(tw.change(5), 1)}"]
    if v["vol_ratio"] is not None:
        vr = v["vol_ratio"]
        tag = ("價漲量增" if vr >= 1.1 else "價漲量平") if c > 0 else ("價跌量增" if vr >= 1.1 else "價跌量縮")
        lines.append(f"▪️ 成交 {v['turnover'][-1][1]:,.0f} 億，均量的 {vr:.2f} 倍 → {tag}")
    if breadth and "up" in breadth:
        lines.append(f"▪️ 上漲 {breadth['up']} 家／下跌 {breadth.get('down', 0)} 家")
    lines.append(f"▪️ 20 日線 {v['ma20']:,.0f}｜60 日線 {v['ma60']:,.0f} →「{tw.trend()}」")
    if breadth and breadth.get("sectors"):
        sec = breadth["sectors"]
        lines.append("🔺 最強：" + "、".join(f"{n} {sp(p, 1)}" for n, p in sec[:3]))
        lines.append("🔻 最弱：" + "、".join(f"{n} {sp(p, 1)}" for n, p in sec[-3:][::-1]))
    posts.append({"text": "📊 台股大盤\n\n" + "\n".join(lines), "visuals": (visuals("類股表現") + visuals("台股大盤")[1:])[:4]})

    # ---- 籌碼與台積電
    lines = []
    if inst:
        lines.append(f"▪️ 外資 {inst['foreign']:+,.1f} 億｜投信 {inst['trust']:+,.1f} 億｜自營 {inst['dealer']:+,.1f} 億")
        lines.append(f"▪️ 外資近 {inst['days']} 日合計 {inst['foreign_5d']:+,.0f} 億")
    if margin:
        lines.append(f"▪️ 融資餘額 {margin['balance']:,.0f} 億（{margin['change']:+,.1f} 億）")
    if "2330.TW" in m:
        s = m["2330.TW"]
        lines.append(f"▪️ 台積電 {s.last:,.0f} 元（{sp(s.change())}），近 5 日 {sp(s.change(5), 1)}")
        if "TSM" in m and "TWD=X" in m and m["TSM"].date >= s.date:
            prem = (m["TSM"].last / 5 * m["TWD=X"].last / s.last - 1) * 100
            lines.append(f"▪️ ADR {'溢價' if prem > 0 else '折價'} {abs(prem):.1f}%")
    if lines:
        quip = ""
        if margin and margin["change"] > 0 and c < 0:
            quip = "\n\n🐻 空空：跌的時候融資還在增加，小心有人借錢接刀。"
        elif margin and margin["change"] < 0 and c > 0:
            quip = "\n\n🐂 多多：漲的時候融資減少，籌碼很乾淨！"
        elif inst and inst["foreign_streak"] >= 3:
            quip = f"\n\n🐢 龜爺：外資連 {inst['foreign_streak']} 天{'買' if inst['foreign'] > 0 else '賣'}，方向很一致，值得留意。"
        posts.append({"text": "💰 籌碼與台積電\n\n" + "\n".join(lines) + quip, "visuals": visuals("籌碼動向", "台積電")[:4]})

    # ---- 美股與總經
    lines = []
    us = [(n, m[k]) for n, k in (("標普", "^GSPC"), ("那指", "^IXIC"), ("道瓊", "^DJI")) if k in m]
    if us:
        lines.append("▪️ " + "｜".join(f"{n} {sp(s.change())}" for n, s in us))
    if "^SOX" in m:
        lines.append(f"▪️ 費半 {sp(m['^SOX'].change())}（5 日 {sp(m['^SOX'].change(5), 1)}）")
    mega = sorted([m[k] for k in MEGACAPS if k in m], key=lambda s: -s.change())
    if mega:
        lines.append(f"▪️ 七巨頭：{mega[0].name} {sp(mega[0].change())} 最強，{mega[-1].name} {sp(mega[-1].change())} 最弱")
    if "^VIX" in m:
        vx = m["^VIX"].last
        mood = "過度樂觀" if vx < 13 else "樂觀" if vx < 17 else "正常" if vx < 22 else "偏緊張" if vx < 30 else "恐慌"
        lines.append(f"▪️ VIX {vx:.1f}（{mood}）")
    if "^TNX" in m:
        lines.append(f"▪️ 美債 10 年 {m['^TNX'].last:.2f}%（{m['^TNX'].diff() * 100:+.0f} bp）")
    if "TWD=X" in m:
        fx = m["TWD=X"]
        lines.append(f"▪️ 美元兌台幣 {fx.last:.2f}（5 日台幣{'升' if fx.change(5) < 0 else '貶'} {abs(fx.change(5)):.2f}%）")
    comm = [(n, m[k]) for n, k in (("黃金", "GC=F"), ("原油", "CL=F"), ("比特幣", "BTC-USD")) if k in m]
    if comm:
        lines.append("▪️ " + "｜".join(f"{n} {sp(s.change(), 1)}" for n, s in comm))
    if lines:
        posts.append({"text": "🌎 美股與總經\n\n" + "\n".join(lines), "visuals": visuals("美股", "利率與匯率")[:4]})

    # ---- 多空總結＋明日觀察
    txt = (f"⚖️ 多空總結\n\n🐂 多方：{'、'.join(bull[:4]) or '暫時沒有'}\n🐻 空方：{'、'.join(bear[:4]) or '暫時沒有'}\n"
           f"🐢 龜爺：{v['verdict']}\n\n👀 接下來觀察\n" + "\n".join(f"▪️ {w}" for w in v["watch_pts"]))
    posts.append({"text": txt, "visuals": visuals("多空總結")[1:2] or visuals("多空總結")[:1]})
    posts.append({"text": f"🎬 影片完整版：{{youtube_url}}\n\n⚠️ 資料整理，不構成投資建議。\n資料：Yahoo Finance、臺灣證券交易所", "visuals": []})
    return posts
