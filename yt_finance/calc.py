"""賺錢心經「實際算給你看」：用程式算出例子裡的數字，並畫成圖卡。

每個函式回傳 (圖卡, 數值字典)。數值字典裡的字串可以直接放進台詞，例如 "{fv}"。
有些例子用真實歷史資料（Yahoo Finance），會在圖上標註資料期間。
"""
from __future__ import annotations

import datetime as dt

from PIL import Image

from yt_finance import cards
from yt_finance.cards import _fig, _png
from yt_finance.data import _get

BLUE, ORANGE, PURPLE, RED, GREEN, GREY = "#1f3a68", "#f2994a", "#9b51e0", "#d63031", "#18a058", "#9aa4b5"


def wan(x: float) -> str:
    """金額轉成「XX 萬」或「X 億 XXXX 萬」的口語寫法。"""
    x = round(x / 1e4)
    if x >= 10000:
        y, r = divmod(x, 10000)
        return f"{y} 億" + (f" {r:,} 萬" if r else "")
    return f"{x:,} 萬"


def fv_monthly(monthly: float, rate: float, years: int, start: float = 0) -> list[float]:
    """每月定額投入、年化報酬 rate，回傳每年年底的資產。"""
    r = (1 + rate) ** (1 / 12) - 1
    bal, out = start, [start]
    for m in range(years * 12):
        bal = bal * (1 + r) + monthly
        if (m + 1) % 12 == 0:
            out.append(bal)
    return out


def _lines(series: list[tuple[str, list[float], str]], title: str, size, xlabel="年", yfmt=wan, note: str = "", legend="upper left") -> Image.Image:
    fig, ax = _fig(size)
    for name, ys, color in series:
        ax.plot(range(len(ys)), ys, lw=4, color=color, label=name)
        ax.annotate(yfmt(ys[-1]), (len(ys) - 1, ys[-1]), xytext=(-8, 8), textcoords="offset points",
                    ha="right", fontsize=21, weight="bold", color=color)
    ax.yaxis.set_major_formatter(lambda v, _: yfmt(v))
    ax.tick_params(labelsize=17, colors="#555")
    ax.set_xlabel(xlabel, fontsize=18, color="#555")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=19, loc=legend, framealpha=0.85)
    ax.set_title(title, fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    if note:
        fig._note = note
    img = _png(fig)
    n = max(len(ys) for _, ys, _ in series)
    img.anim = {"type": "line", "w": size[0], "h": size[1], "title": title, "yfmt": "wan", "note": note, "xlabel": xlabel,
                "xticks": [[i, str(i)] for i in range(0, n, 5)],
                "series": [{"name": nm, "color": c, "values": list(ys), "dash": c == GREY} for nm, ys, c in series]}
    return img


# ------------------------------------------------------------------ 純計算的例子
def compound(size, monthly=5000, rate=0.06, years=30, delay=10):
    now = fv_monthly(monthly, rate, years)
    late = fv_monthly(monthly, rate, years - delay)
    late = [0.0] * delay + late
    principal = [monthly * 12 * y for y in range(years + 1)]
    img = _lines([("現在開始", now, BLUE), (f"晚 {delay} 年開始", late, ORANGE), ("只存不投資（本金）", principal, GREY)],
                 f"每月投入 {monthly:,} 元、年報酬 {rate * 100:.0f}%", size, note="假設報酬率固定、未計稅費，僅為示意")
    return img, {
        "fv": wan(now[-1]), "principal": wan(principal[-1]), "interest": wan(now[-1] - principal[-1]),
        "fv_late": wan(late[-1]), "gap": wan(now[-1] - late[-1]), "years": years, "delay": delay,
        "rule72": f"{72 / (rate * 100):.0f}", "rate": f"{rate * 100:.0f}%", "monthly": f"{monthly:,}",
        "ratio": f"{now[-1] / principal[-1]:.1f}",
    }


def emergency(size, expenses=(20000, 30000, 40000), months=(3, 6)):
    rows = [[f"{e:,} 元"] + [wan(e * m) for m in months] for e in expenses]
    img = cards.grid_card("緊急預備金要準備多少？", ["每月生活支出"] + [f"準備 {m} 個月" for m in months], rows, size)
    # 被迫賣股的例子：投入 30 萬，市場跌 30% 時急需 10 萬
    invest, need, drop = 300000, 100000, 0.30
    sell_ratio = need / (invest * (1 - drop))
    return img, {"e_low": wan(expenses[0] * 3), "e_high": wan(expenses[1] * 6), "need": wan(need),
                 "sell_pct": f"{sell_ratio * 100:.0f}%", "locked_loss": wan(need / (1 - drop) - need)}


def pay_yourself(size, salary=40000, rates=(0.05, 0.1, 0.2, 0.3), target=1_000_000, ret=0.05):
    rows = []
    vals = {}
    for r in rates:
        monthly = salary * r
        bal, months = 0.0, 0
        mr = (1 + ret) ** (1 / 12) - 1
        while bal < target and months < 600:
            bal = bal * (1 + mr) + monthly
            months += 1
        yrs = months / 12
        rows.append([f"{r * 100:.0f}%", f"{monthly:,.0f} 元", f"{yrs:.1f} 年"])
        vals[f"y{int(r * 100)}"] = f"{yrs:.1f}"
    img = cards.grid_card(f"月薪 {salary:,} 元，存到 {wan(target)} 要多久？", ["儲蓄率", "每月存", "需要時間"], rows, size,
                          note=f"假設存下的錢每年報酬 {ret * 100:.0f}%，僅為示意")
    vals.update({"salary": f"{salary:,}", "target": wan(target)})
    return img, vals


def leverage(size):
    moves = [0.3, 0.1, -0.1, -0.3, -0.5]
    rows = []
    cell = lambda x: (f"{x * 100:+.0f}%" + ("（歸零）" if x <= -1 else ""), cards.UP if x > 0 else cards.DOWN)
    for mv in moves:
        rows.append([f"{'漲' if mv > 0 else '跌'} {abs(mv) * 100:.0f}%", cell(mv), cell(max(-1, 2 * mv)), cell(max(-1, 3 * mv))])
    img = cards.grid_card("槓桿放大的不只是獲利", ["標的漲跌", "不開槓桿", "2 倍槓桿", "3 倍槓桿"], rows, size,
                          note="簡化計算，未含利息與費用；實際上虧損到一定程度就會先被斷頭")
    # 波動耗損：先跌 10% 再漲回原點
    up = 1 / 0.9 - 1
    two = (1 - 0.2) * (1 + 2 * up)
    return img, {"up_back": f"{up * 100:.1f}%", "two_end": f"{abs(two - 1) * 100:.1f}%"}


def fees(size, principal=1_000_000, gross=0.07, years=30, levels=(0.002, 0.005, 0.01, 0.015)):
    series, vals = [], {}
    colors = [BLUE, GREEN, ORANGE, RED]
    for f, c in zip(levels, colors):
        ys = [principal * (1 + gross - f) ** y for y in range(years + 1)]
        series.append((f"費用 {f * 100:.1f}%", ys, c))
        vals[f"f{int(f * 1000)}"] = wan(ys[-1])
    img = _lines(series, f"{wan(principal)}放 {years} 年、未扣費報酬 {gross * 100:.0f}%", size, note="假設報酬率固定，僅為示意")
    lo, hi = series[0][1][-1], series[2][1][-1]
    vals.update({"diff": wan(lo - hi), "diff_pct": f"{(1 - hi / lo) * 100:.0f}%", "principal": wan(principal), "years": years})
    return img, vals


def car(size, price=1_000_000, years=10, running=60000, residual=0.3, ret=0.06):
    cost = price * (1 - residual) + running * years
    invest = fv_monthly(running / 12, ret, years, start=0)[-1] + price * (1 + ret) ** years
    rows = [["車價", wan(price)], [f"{years} 年折舊（剩 {residual * 100:.0f}% 殘值）", wan(price * (1 - residual))],
            [f"油錢、保險、停車、保養（每年 {wan(running)}）", wan(running * years)],
            [(f"{years} 年總成本", cards.UP), (wan(cost), cards.UP)],
            [(f"同樣的錢拿去投資，{years} 年後", cards.DOWN), (wan(invest), cards.DOWN)]]
    img = cards.grid_card("一台車的真實成本", ["項目", "金額"], rows, size, note=f"示意：投資年報酬假設 {ret * 100:.0f}%，車價一開始投入、每年費用逐月投入")
    return img, {"cost": wan(cost), "invest": wan(invest), "years": years, "price": wan(price)}


# ------------------------------------------------------------------ 用真實歷史資料的例子
def _monthly(symbol: str, rng: str = "max") -> list[tuple[dt.date, float]]:
    """月資料（含息調整後價格）。"""
    j = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
             params={"range": rng, "interval": "1mo", "events": "div,splits"}).json()["chart"]["result"][0]
    adj = j["indicators"].get("adjclose", [{}])[0].get("adjclose") or j["indicators"]["quote"][0]["close"]
    out = []
    for ts, p in zip(j["timestamp"], adj):
        if p:
            out.append((dt.datetime.utcfromtimestamp(ts).date(), p))
    return out


def dca(size, symbol="^TWII", name="台股大盤（加權指數）", monthly=5000, years=10):
    px = _monthly(symbol)[-(years * 12 + 1):]
    units = invested = 0.0
    val_line, inv_line = [], []
    for _, p in px[:-1]:
        units += monthly / p
        invested += monthly
        val_line.append(units * p)
        inv_line.append(invested)
    final = units * px[-1][1]
    val_line.append(final)
    inv_line.append(invested)
    # 最大帳面虧損
    worst = min(v / i - 1 for v, i in zip(val_line, inv_line))
    start, end = px[0][0], px[-1][0]
    fig, ax = _fig(size)
    ax.plot(range(len(val_line)), val_line, lw=4, color=BLUE, label="資產市值")
    ax.plot(range(len(inv_line)), inv_line, lw=3, color=GREY, ls="--", label="累積投入本金")
    ax.fill_between(range(len(val_line)), inv_line, val_line, where=[v >= i for v, i in zip(val_line, inv_line)], color=RED, alpha=0.12)
    ax.fill_between(range(len(val_line)), inv_line, val_line, where=[v < i for v, i in zip(val_line, inv_line)], color=GREEN, alpha=0.18)
    ax.yaxis.set_major_formatter(lambda v, _: wan(v))
    yt = [i for i, (d, _) in enumerate(px) if d.month == 1]
    yt = yt[:: max(1, len(yt) // 6)]
    ax.set_xticks(yt, [str(px[i][0].year) for i in yt], fontsize=17)
    ax.tick_params(labelsize=17, colors="#555")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=19, loc="upper left")
    ax.set_title(f"每月定額 {monthly:,} 元買 {name}", fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    fig._note = f"資料：Yahoo Finance，以加權指數月收盤模擬，{start:%Y/%m}～{end:%Y/%m}，未含股息與費用。過去績效不代表未來。"
    img = _png(fig)
    img.anim = {"type": "line", "w": size[0], "h": size[1], "title": f"每月定額 {monthly:,} 元買 {name}", "yfmt": "wan", "draw": 3.4,
                "note": fig._note, "xticks": [[i, str(px[i][0].year)] for i in yt],
                "series": [{"name": "資產市值", "color": BLUE, "values": val_line, "fill": True},
                           {"name": "累積投入本金", "color": GREY, "values": inv_line, "dash": True, "label": True}]}
    return img, {
        "dca_name": name, "dca_years": years, "dca_monthly": f"{monthly:,}", "dca_invested": wan(invested), "dca_final": wan(final),
        "dca_ret": f"{(final / invested - 1) * 100:.0f}%", "dca_worst": f"{abs(worst) * 100:.0f}%", "dca_start": f"{start.year} 年",
    }


def _daily(symbol: str) -> list[tuple[dt.date, float]]:
    j = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
             params={"range": "max", "interval": "1d"}).json()["chart"]["result"][0]
    out = []
    for ts, p in zip(j["timestamp"], j["indicators"]["quote"][0]["close"]):
        if p:
            out.append((dt.datetime.utcfromtimestamp(ts).date(), p))
    return out


def yearly_drops(size, symbol="^TWII", name="台股加權指數", years=20):
    """每年的「年內最大跌幅」與「全年報酬」：幾乎每年都會跌一段，但多數年份最後是賺的。"""
    px = _daily(symbol)
    this_year = px[-1][0].year
    by_year: dict[int, list[float]] = {}
    for d, p in px:
        by_year.setdefault(d.year, []).append(p)
    yrs = [y for y in sorted(by_year) if this_year - years <= y < this_year and y - 1 in by_year]
    rows = []
    for y in yrs:
        prev_close = by_year[y - 1][-1]
        pk, worst = prev_close, 0.0
        for p in by_year[y]:
            pk = max(pk, p)
            worst = min(worst, p / pk - 1)
        rows.append((y, worst * 100, (by_year[y][-1] / prev_close - 1) * 100))
    fig, ax = _fig(size)
    xs = range(len(rows))
    ax.bar(xs, [r[2] for r in rows], color=[RED if r[2] > 0 else GREEN for r in rows], alpha=0.85, label="全年報酬")
    ax.scatter(xs, [r[1] for r in rows], color="#28283a", s=90, zorder=5, label="年內最大跌幅")
    for i, r in enumerate(rows):
        ax.text(i, r[1] - 3, f"{r[1]:.0f}", ha="center", va="top", fontsize=13, color="#28283a")
    ax.axhline(0, color="#888", lw=1.5)
    ax.set_xticks(list(xs), [str(r[0])[2:] for r in rows], fontsize=15)
    ax.tick_params(labelsize=16, colors="#555")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=18, loc="upper left")
    ax.set_title(f"{name}：每年都會跌，但多數年份是賺的", fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    fig._note = f"資料：Yahoo Finance 日收盤價，{rows[0][0]}～{rows[-1][0]} 年，未含股息。過去績效不代表未來。"
    avg_drop = sum(r[1] for r in rows) / len(rows)
    pos = sum(1 for r in rows if r[2] > 0)
    big = sum(1 for r in rows if r[1] <= -10)
    worst = min(rows, key=lambda r: r[1])
    return _png(fig), {
        "yd_years": len(rows), "yd_first": rows[0][0], "yd_last": rows[-1][0], "yd_avg_drop": f"{abs(avg_drop):.0f}%",
        "yd_pos": pos, "yd_big": big, "yd_worst": f"{abs(worst[1]):.0f}%", "yd_worst_year": f"{worst[0]} 年",
        "yd_worst_ret": f"{'漲' if worst[2] > 0 else '跌'} {abs(worst[2]):.0f}%",
    }


def diversify(size, years=10):
    a = {(d.year, d.month): p for d, p in _monthly("^TWII", f"{years}y")}
    b = {(d.year, d.month): p for d, p in _monthly("^GSPC", f"{years}y")}
    dates = sorted(set(a) & set(b))

    def path(w):
        v, out = 1.0, [1.0]
        for d0, d1 in zip(dates, dates[1:]):
            v *= 1 + w * (a[d1] / a[d0] - 1) + (1 - w) * (b[d1] / b[d0] - 1)
            out.append(v)
        return out

    def mdd(xs):
        pk, worst = xs[0], 0.0
        for x in xs:
            pk = max(pk, x)
            worst = min(worst, x / pk - 1)
        return worst

    tw, us, mix = path(1), path(0), path(0.5)
    fig, ax = _fig(size)
    for nm, ys, c in (("只買台股", tw, RED), ("只買美股", us, BLUE), ("台美各一半（每月再平衡）", mix, PURPLE)):
        ax.plot(range(len(ys)), ys, lw=4 if "一半" in nm else 3, color=c, label=f"{nm}　最大回檔 {abs(mdd(ys)) * 100:.0f}%")
    yt = [i for i, d in enumerate(dates) if d[1] == 1]
    yt = yt[:: max(1, len(yt) // 6)]
    ax.set_xticks(yt, [str(dates[i][0]) for i in yt], fontsize=17)
    ax.tick_params(labelsize=17, colors="#555")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f} 倍")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=18, loc="upper left")
    ax.set_title(f"近 {years} 年：分散 vs 集中（1 元變成幾元）", fontsize=30, loc="left", weight="bold", color="#28283a", pad=16)
    fig._note = "資料：Yahoo Finance 月收盤價指數（未含股息、未計匯率），僅為示意。過去績效不代表未來。"
    img = _png(fig)
    img.anim = {"type": "line", "w": size[0], "h": size[1], "title": f"近 {years} 年：分散 vs 集中（1 元變成幾元）", "yfmt": "x",
                "zero": False, "draw": 3.4, "note": fig._note, "xticks": [[i, str(dates[i][0])] for i in yt],
                "series": [{"name": "只買台股", "color": RED, "values": tw}, {"name": "只買美股", "color": BLUE, "values": us},
                           {"name": "台美各半", "color": PURPLE, "values": mix}]}
    return img, {
        "mdd_tw": f"{abs(mdd(tw)) * 100:.0f}%", "mdd_us": f"{abs(mdd(us)) * 100:.0f}%", "mdd_mix": f"{abs(mdd(mix)) * 100:.0f}%",
        "x_tw": f"{tw[-1]:.1f}", "x_us": f"{us[-1]:.1f}", "x_mix": f"{mix[-1]:.1f}", "div_years": years,
    }


CALCS = {"compound": compound, "emergency": emergency, "pay_yourself": pay_yourself, "leverage": leverage, "fees": fees,
         "car": car, "dca": dca, "yearly_drops": yearly_drops, "diversify": diversify}


# ------------------------------------------------------------------ 第二批主題
def inflation(size, amount=1_000_000, years=30, rates=(0.02, 0.03), deposit=0.017):
    series, vals = [], {}
    colors = [ORANGE, RED]
    for r, c in zip(rates, colors):
        ys = [amount / (1 + r) ** y for y in range(years + 1)]
        series.append((f"通膨 {r * 100:.0f}%：實際購買力", ys, c))
        vals[f"pp{int(r * 100)}_20"] = wan(ys[20])
        vals[f"pp{int(r * 100)}_30"] = wan(ys[30])
    real = [amount * ((1 + deposit) / (1 + rates[0])) ** y for y in range(years + 1)]
    series.append((f"放定存 {deposit * 100:.1f}%（扣掉 2% 通膨）", real, BLUE))
    img = _lines(series, f"{wan(amount)}放著不動，購買力剩多少？", size, note="示意：通膨與定存利率皆為假設值、固定不變", legend="lower left")
    vals.update({"amount": wan(amount), "half2": f"{72 / (rates[0] * 100):.0f}", "dep": f"{deposit * 100:.1f}%",
                 "dep_real_30": wan(real[30])})
    return img, vals


def credit_card(size, balance=50_000, apr=0.15, pays=(2_000, 3_000, 5_000)):
    rows, vals = [], {}
    r = apr / 12
    for pay in pays:
        bal, months, interest = float(balance), 0, 0.0
        while bal > 0 and months < 600:
            i = bal * r
            interest += i
            bal = bal + i - pay
            months += 1
        rows.append([f"每月繳 {pay:,} 元", f"{months} 個月", (f"{interest:,.0f} 元", cards.UP)])
        vals[f"m{pay}"] = months
        vals[f"i{pay}"] = f"{interest:,.0f}"
    rows.append([("一次繳清", cards.DOWN), ("當月", cards.DOWN), ("0 元", cards.DOWN)])
    img = cards.grid_card(f"刷了 {balance:,} 元，用循環慢慢還（年利率 {apr * 100:.0f}%）", ["還款方式", "還清時間", "總利息"], rows, size,
                          note="示意：以每月複利計算，未含違約金與手續費")
    vals.update({"balance": f"{balance:,}", "apr": f"{apr * 100:.0f}%"})
    return img, vals


def retirement(size, expense=40_000, real=0.04, ages=(25, 35, 45), retire_age=65):
    target = expense * 12 * 25  # 4% 法則
    r = (1 + real) ** (1 / 12) - 1
    rows, vals = [], {}
    for a in ages:
        n = (retire_age - a) * 12
        monthly = target * r / ((1 + r) ** n - 1)
        rows.append([f"{a} 歲開始", f"{retire_age - a} 年", (f"每月 {monthly:,.0f} 元", cards.UP if a == ages[-1] else cards.INK)])
        vals[f"a{a}"] = f"{monthly:,.0f}"
    img = cards.grid_card(f"退休後每月花 {expense:,} 元，要存到 {wan(target)}", ["幾歲開始", "距離 65 歲", "每月要存"], rows, size,
                          note=f"示意：4% 法則估算目標；以扣除通膨後的實質報酬 {real * 100:.0f}% 計算；未含勞保、勞退給付")
    vals.update({"target": wan(target), "expense": f"{expense:,}", "real": f"{real * 100:.0f}%"})
    return img, vals


def mortgage(size, price=15_000_000, down=0.2, rate=0.022, years=30, rent=25_000, alt=0.05):
    loan = price * (1 - down)
    r, n = rate / 12, years * 12
    pmt = loan * r / (1 - (1 + r) ** -n)
    interest = pmt * n - loan
    dp = price * down
    dp_fv = dp * (1 + alt) ** years
    rows = [["房價", wan(price)], [f"頭期款（{down * 100:.0f}%）", wan(dp)], [f"貸款 {years} 年、利率 {rate * 100:.1f}%：每月", f"{pmt:,.0f} 元"],
            [(f"{years} 年總利息", cards.UP), (wan(interest), cards.UP)], ["同地段租金（假設）：每月", f"{rent:,} 元"],
            [(f"頭期款改拿去投資（年報酬 {alt * 100:.0f}%），{years} 年後", cards.DOWN), (wan(dp_fv), cards.DOWN)]]
    img = cards.grid_card("買房 vs 租房：先看數字", ["項目", "金額"], rows, size, note="示意：未含稅費、裝潢、管理費、維修與房價漲跌")
    return img, {"price": wan(price), "dp": wan(dp), "pmt": f"{pmt:,.0f}", "interest": wan(interest), "rent": f"{rent:,}",
                 "dp_fv": wan(dp_fv), "rate": f"{rate * 100:.1f}%", "years": years}


def dividend(size, price=100, div=5):
    after = price - div
    rows = []
    for name, p_end in (("填息：股價漲回 100 元", price), ("沒填息：停在 95 元", after), ("貼息：再跌到 90 元", after - 5)):
        total = (p_end + div) / price - 1
        rows.append([name, f"{p_end} 元", (f"{total * 100:+.0f}%", cards.UP if total > 0 else cards.DOWN if total < 0 else cards.INK)])
    img = cards.grid_card(f"股價 {price} 元、配息 {div} 元，你真的賺到了嗎？", ["除息後的走勢", "股價", "總報酬（含股息）"], rows, size,
                          note="除息當天股價會先扣掉股息；單筆股利 2 萬元以上另扣 2.11% 二代健保補充保費")
    img.anim = {"type": "dividend", "w": size[0], "h": size[1], "title": f"除息：股價 {price} 元、配息 {div} 元", "price": price, "div": div,
                "caption": "除息當下，總資產沒有變多",
                "outcomes": [{"t": f"填息：漲回 {price} 元 → +5%", "c": RED}, {"t": f"沒填息：停在 {after} 元 → 0%", "c": "#28283a"},
                             {"t": "貼息：跌到 90 元 → -5%", "c": GREEN}]}
    return img, {"price": price, "div": div, "after": after}


def budget(size, salary=40_000):
    rows = [["50% 必要支出", f"{salary * 0.5:,.0f} 元", "房租、餐費、交通、帳單"],
            ["30% 想要的", f"{salary * 0.3:,.0f} 元", "娛樂、購物、旅遊"],
            [("20% 存錢與投資", cards.DOWN), (f"{salary * 0.2:,.0f} 元", cards.DOWN), ("預備金、還債、投資", cards.DOWN)]]
    img = cards.grid_card(f"月薪 {salary:,} 元的 50/30/20 預算法", ["分類", "金額", "例子"], rows, size,
                          note="比例可以依生活調整，重點是每月先把 20% 撥出來")
    return img, {"salary": f"{salary:,}", "need": f"{salary * 0.5:,.0f}", "want": f"{salary * 0.3:,.0f}", "save": f"{salary * 0.2:,.0f}"}


def recovery(size, losses=(0.1, 0.2, 0.3, 0.5, 0.8)):
    rows, vals = [], {}
    for l in losses:
        need = 1 / (1 - l) - 1
        rows.append([(f"虧 {l * 100:.0f}%", cards.DOWN), (f"要賺 {need * 100:.1f}%", cards.UP)])
        vals[f"r{int(l * 100)}"] = f"{need * 100:.1f}%".replace(".0%", "%")
    img = cards.grid_card("虧損之後，要賺多少才能回本？", ["虧損", "回本需要的漲幅"], rows, size, note="虧得越多，回本越難，而且難度不是線性增加")
    img.anim = {"type": "recovery", "w": size[0], "h": size[1], "title": "虧損之後，要賺多少才能回本？",
                "losses": [int(l * 100) for l in losses], "note": "虧得越多，回本越難，而且難度不是線性增加"}
    return img, vals


CALCS.update({"inflation": inflation, "credit_card": credit_card, "retirement": retirement, "mortgage": mortgage,
              "dividend": dividend, "budget": budget, "recovery": recovery})
