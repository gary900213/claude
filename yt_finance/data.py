"""抓免費的市場與經濟資料。

- Yahoo Finance chart API：台股加權、台積電、美股指數、費半、美債殖利率、美元指數、台幣、比特幣
- 證交所：三大法人買賣超
- 美國勞工統計局 BLS 公開 API：CPI、核心 CPI、失業率、非農就業（不需要 key，每天每個 IP 有次數限制）
"""
from __future__ import annotations

import datetime as dt
import re
import time
from dataclasses import dataclass

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; market-recap/1.0)"}

# 代號 → (中文名稱, 單位, 小數位)
SYMBOLS = {
    "^TWII": ("台股加權指數", "點", 0),
    "2330.TW": ("台積電", "元", 0),
    "^GSPC": ("標普 500", "點", 0),
    "^IXIC": ("那斯達克", "點", 0),
    "^DJI": ("道瓊工業", "點", 0),
    "^SOX": ("費城半導體", "點", 0),
    "^TNX": ("美國 10 年期公債殖利率", "%", 2),
    "DX-Y.NYB": ("美元指數", "", 2),
    "TWD=X": ("美元兌台幣", "", 2),
    "BTC-USD": ("比特幣", "美元", 0),
    "^VIX": ("VIX 恐慌指數", "", 2),
    "GC=F": ("黃金", "美元", 0),
    "CL=F": ("原油", "美元", 2),
    "TSM": ("台積電 ADR", "美元", 2),
    "NVDA": ("輝達", "美元", 2),
    "AAPL": ("蘋果", "美元", 2),
    "MSFT": ("微軟", "美元", 2),
    "AMZN": ("亞馬遜", "美元", 2),
    "GOOGL": ("Google", "美元", 2),
    "META": ("Meta", "美元", 2),
    "TSLA": ("特斯拉", "美元", 2),
}
MEGACAPS = ["NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA"]


@dataclass
class Series:
    symbol: str
    name: str
    unit: str
    digits: int
    dates: list[dt.date]
    closes: list[float]

    @property
    def last(self) -> float:
        return self.closes[-1]

    @property
    def date(self) -> dt.date:
        return self.dates[-1]

    def change(self, n: int = 1) -> float:
        """n 個交易日的漲跌幅（%）。"""
        if len(self.closes) <= n:
            return 0.0
        return (self.closes[-1] / self.closes[-1 - n] - 1) * 100

    def diff(self, n: int = 1) -> float:
        return self.closes[-1] - self.closes[-1 - n]

    def ma(self, n: int) -> float:
        xs = self.closes[-n:]
        return sum(xs) / len(xs)

    def trend(self) -> str:
        """多頭／空頭／盤整：收盤價相對 20 日與 60 日均線的位置。"""
        a, b = self.last > self.ma(20), self.last > self.ma(60)
        return "多頭" if a and b else "空頭" if not a and not b else "盤整"


def _get(url: str, **kw) -> requests.Response:
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=30, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"抓取失敗：{url}")


def yahoo(symbol: str, rng: str = "6mo") -> Series:
    r = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}", params={"range": rng, "interval": "1d"})
    res = r.json()["chart"]["result"][0]
    tz = res["meta"].get("gmtoffset", 0)
    dates, closes = [], []
    for ts, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if c is None:
            continue
        d = dt.datetime.fromtimestamp(ts + tz, dt.timezone.utc).date()
        if dates and dates[-1] == d:
            closes[-1] = c
        else:
            dates.append(d)
            closes.append(c)
    # 盤中還沒收盤的那根 K 棒不算（加密貨幣 24 小時交易，不處理）
    reg = res["meta"].get("currentTradingPeriod", {}).get("regular", {})
    if symbol != "BTC-USD" and reg.get("start", 0) <= time.time() < reg.get("end", 0) and len(closes) > 1:
        dates.pop()
        closes.pop()
    name, unit, digits = SYMBOLS.get(symbol, (symbol, "", 2))
    return Series(symbol, name, unit, digits, dates, closes)


def market() -> dict[str, Series]:
    out = {}
    for sym in SYMBOLS:
        try:
            out[sym] = yahoo(sym, "1y" if sym == "^TWII" else "6mo")
        except Exception as e:  # 單一商品失敗不影響其他
            print(f"⚠️ {sym}: {e}")
    return out


def _twse(path: str, **params) -> dict | None:
    try:
        j = _get(f"https://www.twse.com.tw/rwd/zh/{path}", params={**params, "response": "json"}).json()
    except (RuntimeError, ValueError):
        return None
    return j if j.get("stat") == "OK" else None


def _num(x: str) -> float:
    try:
        return float(re.sub(r"[^\d.\-]", "", x.split("(")[0]))
    except ValueError:
        return 0.0


def tw_today() -> dt.date:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()


def institutional(days: int = 5, max_back: int = 14, until: dt.date | None = None) -> dict | None:
    """證交所三大法人買賣超（單位：億元）。回傳最近一天＋最近 days 個交易日的外資序列（算連續買賣超）。"""
    start = until or tw_today()
    hist = []
    for k in range(max_back):
        d = start - dt.timedelta(days=k)
        if d.weekday() >= 5:
            continue
        j = _twse("fund/BFI82U", type="day", dayDate=d.strftime("%Y%m%d"))
        if not j or not j.get("data"):
            continue
        net = {row[0]: float(row[3].replace(",", "")) / 1e8 for row in j["data"]}
        f = sum(v for k2, v in net.items() if k2.startswith("外資"))
        t = sum(v for k2, v in net.items() if k2.startswith("投信"))
        dl = sum(v for k2, v in net.items() if k2.startswith("自營商"))
        hist.append({"date": d, "foreign": f, "trust": t, "dealer": dl, "total": f + t + dl})
        if len(hist) >= days:
            break
    if not hist:
        return None
    out = dict(hist[0])
    sign = hist[0]["foreign"] > 0
    streak = 0
    for h in hist:
        if (h["foreign"] > 0) != sign:
            break
        streak += 1
    out["foreign_streak"] = streak  # 連續買（或賣）超天數（最多 days 天）
    out["foreign_5d"] = sum(h["foreign"] for h in hist)
    out["days"] = len(hist)
    return out


def tw_breadth_sectors(d: dt.date) -> dict | None:
    """上漲／下跌家數、成交金額、類股漲跌幅。"""
    ms = _twse("afterTrading/MI_INDEX", date=d.strftime("%Y%m%d"), type="MS")
    ind = _twse("afterTrading/MI_INDEX", date=d.strftime("%Y%m%d"), type="IND")
    if not ms:
        return None
    out: dict = {"date": d}
    for t in ms.get("tables", []):
        title = t.get("title") or ""
        if "漲跌證券數" in title:
            rows = {r[0]: r for r in t["data"]}
            for key, name in (("上漲", "up"), ("下跌", "down"), ("持平", "flat")):
                row = next((v for k, v in rows.items() if k.startswith(key)), None)
                if row:
                    out[name] = int(_num(row[2]))
                    m = re.search(r"\((\d+)\)", row[2])
                    if m:
                        out[name + "_limit"] = int(m[1])
    if ind:
        sec = []
        for t in ind.get("tables", []):
            if "價格指數(臺灣證券交易所)" not in (t.get("title") or ""):
                continue
            for r in t["data"]:
                name = r[0]
                if name.endswith("類指數") and not name.startswith(("電子工業", "化學生技醫療", "水泥窯製", "塑膠化工", "機電")):
                    if "-" == r[4].strip("-") or not re.search(r"\d", r[4]):
                        continue
                    pct = _num(r[4])
                    sec.append((name.replace("類指數", ""), pct))
        out["sectors"] = sorted(sec, key=lambda x: -x[1])
    return out


def tw_turnover(d: dt.date) -> list[tuple[dt.date, float]]:
    """每日成交金額（億元），涵蓋本月與上個月。"""
    out = []
    first = d.replace(day=1)
    for m in (first - dt.timedelta(days=1), d):
        j = _twse("afterTrading/FMTQIK", date=m.strftime("%Y%m01"))
        if not j:
            continue
        for r in j["data"]:
            y, mo, da = (int(x) for x in r[0].split("/"))
            out.append((dt.date(y + 1911, mo, da), _num(r[2]) / 1e8))
    return sorted(x for x in out if x[0] <= d)


def tw_margin(d: dt.date) -> dict | None:
    """融資餘額（億元）與單日增減。"""
    j = _twse("marginTrading/MI_MARGN", date=d.strftime("%Y%m%d"), selectType="MS")
    if not j:
        return None
    for t in j.get("tables", []):
        for r in t.get("data", []):
            if r[0].startswith("融資金額"):
                prev, now = _num(r[4]) / 1e5, _num(r[5]) / 1e5  # 仟元 → 億元
                return {"date": d, "balance": now, "change": now - prev}
    return None


# ------------------------------------------------------------------ 美國經濟數據
BLS = {
    "CUUR0000SA0": "cpi",
    "CUUR0000SA0L1E": "core_cpi",
    "LNS14000000": "unemployment",
    "CES0000000001": "payrolls",
}


def macro() -> dict | None:
    year = dt.date.today().year
    try:
        r = requests.post(
            "https://api.bls.gov/publicAPI/v2/timeseries/data/",
            json={"seriesid": list(BLS), "startyear": str(year - 2), "endyear": str(year)},
            headers=UA, timeout=60,
        )
        j = r.json()
        if j.get("status") != "REQUEST_SUCCEEDED":
            print("⚠️ BLS:", j.get("message"))
            return None
    except Exception as e:
        print("⚠️ BLS:", e)
        return None
    raw = {}
    for s in j["Results"]["series"]:
        pts = [
            (int(d["year"]), int(d["period"][1:]), float(d["value"]))
            for d in s["data"] if d["period"].startswith("M") and d["period"] != "M13" and d["value"] not in ("-", "")
        ]
        raw[BLS[s["seriesID"]]] = sorted(pts)
    return summarize_macro(raw)


def summarize_macro(raw: dict[str, list[tuple[int, int, float]]]) -> dict:
    """把月資料整理成影片要用的數字。raw 值為 (年, 月, 數值) 依時間排序。"""

    def yoy(pts, back=0):
        y, m, v = pts[-1 - back]
        prev = {(a, b): c for a, b, c in pts}.get((y - 1, m))
        return (v / prev - 1) * 100 if prev else None

    cpi, core, un, pay = raw["cpi"], raw["core_cpi"], raw["unemployment"], raw["payrolls"]
    y, m, _ = cpi[-1]
    return {
        "month": f"{y} 年 {m} 月",
        "cpi_yoy": yoy(cpi), "cpi_yoy_prev": yoy(cpi, 1),
        "core_yoy": yoy(core), "core_yoy_prev": yoy(core, 1),
        "unemployment": un[-1][2], "unemployment_prev": un[-2][2], "unemployment_month": f"{un[-1][0]} 年 {un[-1][1]} 月",
        "payrolls_change": (pay[-1][2] - pay[-2][2]),  # 千人
        "payrolls_avg3": (pay[-1][2] - pay[-4][2]) / 3,
        "cpi_hist": [(f"{a}-{b:02d}", yoy(cpi[: i + 1])) for i, (a, b, _) in enumerate(cpi) if i >= 12][-24:],
    }
