"""抓免費的市場與經濟資料。

- Yahoo Finance chart API：台股加權、台積電、美股指數、費半、美債殖利率、美元指數、台幣、比特幣
- 證交所：三大法人買賣超
- 美國勞工統計局 BLS 公開 API：CPI、核心 CPI、失業率、非農就業（不需要 key，每天每個 IP 有次數限制）
"""
from __future__ import annotations

import datetime as dt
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
}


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
            out[sym] = yahoo(sym)
        except Exception as e:  # 單一商品失敗不影響其他
            print(f"⚠️ {sym}: {e}")
    return out


def institutional(max_back: int = 10) -> dict | None:
    """證交所三大法人買賣超（單位：億元）。從今天往回找最近一個交易日。"""
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    for k in range(max_back):
        d = today - dt.timedelta(days=k)
        try:
            j = _get(
                "https://www.twse.com.tw/rwd/zh/fund/BFI82U",
                params={"type": "day", "dayDate": d.strftime("%Y%m%d"), "response": "json"},
            ).json()
        except RuntimeError:
            continue
        if j.get("stat") != "OK" or not j.get("data"):
            continue
        net = {row[0]: float(row[3].replace(",", "")) / 1e8 for row in j["data"]}
        foreign = sum(v for k2, v in net.items() if k2.startswith("外資"))
        trust = sum(v for k2, v in net.items() if k2.startswith("投信"))
        dealer = sum(v for k2, v in net.items() if k2.startswith("自營商"))
        return {"date": d, "foreign": foreign, "trust": trust, "dealer": dealer, "total": foreign + trust + dealer}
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
