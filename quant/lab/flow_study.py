"""短線「非價格資訊」研究：資金費率、爆倉（持倉量急降）、主動買賣力道。

事前寫下的假設（2026-12-16）：
H1 資金費率結算（00/08/16 UTC）：費率偏高時，多單在結算前平倉避費 → 結算前 1 小時偏跌、結算後回彈；
   費率偏低（負）時相反。預測變數用「上一期已公布的費率」，沒有偷看未來。
H2 爆倉：15 分鐘內持倉量（OI）掉很多（最低 1%）＝大量強制平倉。之後 60 分鐘價格傾向反轉
   （被迫賣完了就沒人賣）。另外看 OI 暴增（最高 1%）的情況。
H3 主動買賣力道：過去 15 分鐘主動買入量占比極端（z 分數 > 2 或 < -2）之後 30 分鐘的走勢。

判斷標準：先看「前段」（較早的資料）有沒有效果，再看「後段」（最近 180 天）是否同方向；
平均每筆毛報酬要明顯大於成本（吃單來回 0.12%、掛單進場約 0.08%）才值得做成策略。

    python -m quant.lab.flow_study --days 730
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ..history import KLINE_COLS, days, fetch_archive, fetch_many, load_funding, read_csv_from_zip

BACK_DAYS = 180


def load_1m(days_n: int, symbol: str = "BTCUSDT") -> pd.DataFrame:
    today = pd.Timestamp.now(tz="UTC").date()
    start = date.fromordinal(today.toordinal() - days_n - 1).replace(day=1)
    blobs = fetch_archive(f"monthly/klines/{symbol}/1m/{symbol}-1m-{{y}}-{{m:02d}}.zip",
                          f"daily/klines/{symbol}/1m/{symbol}-1m-{{d}}.zip", start, today)
    df = pd.concat([read_csv_from_zip(b, KLINE_COLS) for b in blobs], ignore_index=True)
    df.index = pd.to_datetime(df["open_time"].astype("int64"), unit="ms", utc=True)
    df = df[~df.index.duplicated()].sort_index()
    df = df[["open", "high", "low", "close", "volume", "taker_buy_volume"]].astype(float)
    return df[df.index >= df.index[-1] - pd.Timedelta(days=days_n)]


def load_metrics_recent(days_n: int, symbol: str = "BTCUSDT") -> pd.DataFrame:
    today = pd.Timestamp.now(tz="UTC").date()
    rels = [f"daily/metrics/{symbol}/{symbol}-metrics-{d}.zip"
            for d in days(today - timedelta(days=days_n), today - timedelta(days=1))]
    frames = []
    for b in fetch_many(rels):
        try:
            frames.append(read_csv_from_zip(b))
        except Exception:  # noqa: BLE001
            pass
    m = pd.concat(frames, ignore_index=True)
    m.index = pd.to_datetime(m["create_time"], utc=True)
    m = m[~m.index.duplicated()].sort_index()
    m = m[["sum_open_interest"]].astype(float).rename(columns={"sum_open_interest": "oi"})
    m.index = m.index.as_unit("ns")
    return m.where(m > 0)          # 檔案裡偶爾有 0（資料錯誤），當成缺值


def fwd(close: pd.Series, t: pd.DatetimeIndex, start_min: int, end_min: int) -> np.ndarray:
    """從 t+start 到 t+end 分鐘的報酬（用 1 分鐘收盤價；找不到就 NaN）。"""
    a = close.reindex(t + pd.Timedelta(minutes=start_min)).values
    b = close.reindex(t + pd.Timedelta(minutes=end_min)).values
    return b / a - 1


def describe(name: str, sig: pd.Series, y: pd.Series, split: pd.Timestamp) -> list[dict]:
    """sig 是 +1/-1 的方向（假設的方向），y 是之後的報酬；回傳前段／後段／全部的統計。"""
    r = (sig * y).dropna()
    rows = []
    for per, g in (("前段", r[r.index < split]), ("後段", r[r.index >= split]), ("全部", r)):
        n = len(g)
        t = g.mean() / g.std() * np.sqrt(n) if n > 2 and g.std() > 0 else np.nan
        rows.append({"假設": name, "期間": per, "次數": n, "每次平均（未扣成本）": g.mean(),
                     "勝率": (g > 0).mean() if n else np.nan, "t 值": t})
    return rows


def study(days_n: int) -> pd.DataFrame:
    bars = load_1m(days_n)
    close = bars["close"]
    split = close.index[-1] - pd.Timedelta(days=BACK_DAYS)
    rows: list[dict] = []

    # ---------------- H1 資金費率
    fr = load_funding(pd.Timestamp.now(tz="UTC").date())
    fr = fr[fr.index >= close.index[0] + pd.Timedelta(hours=2)]
    prev = fr.shift(1)                       # 上一期已公布的費率（事前就知道）
    hi, lo = prev.quantile(0.8), prev.quantile(0.2)
    sig = pd.Series(np.where(prev >= hi, -1, np.where(prev <= lo, 1, 0)), index=fr.index).replace(0, np.nan)
    for label, a, b in (("結算前 60 分", -60, 0), ("結算前 30 分", -30, 0), ("結算後 60 分", 0, 60)):
        s = sig if b <= 0 else -sig          # 結算前：高費率偏跌；結算後：反過來（回彈）
        y = pd.Series(fwd(close, fr.index, a, b), index=fr.index)
        rows += describe(f"H1 費率極端・{label}", s, y, split)
    # 不分費率高低，單純看結算前後
    y = pd.Series(fwd(close, fr.index, -60, 0), index=fr.index)
    rows += describe("H1 對照：所有結算前 60 分做空", pd.Series(-1.0, index=fr.index), y, split)

    # ---------------- H2 爆倉（OI 急降）
    m = load_metrics_recent(days_n)
    oi = m["oi"]
    d_oi = oi / oi.shift(3) - 1               # 15 分鐘 OI 變化（5 分鐘一筆）
    px = close.reindex(oi.index)
    r15 = px / px.shift(3) - 1
    ok = d_oi.notna() & r15.notna()
    d_oi, r15 = d_oi[ok], r15[ok]
    # 進場：快照後 5 分鐘（保守，假設資料有延遲）；同一個 60 分鐘內只算第一次
    def events(mask: pd.Series) -> pd.DatetimeIndex:
        t = mask[mask].index
        keep, last = [], None
        for x in t:
            if last is None or x - last >= pd.Timedelta(minutes=60):
                keep.append(x)
                last = x
        return pd.DatetimeIndex(keep)

    for q, tag in ((0.01, "OI 急降（最低 1%）"), (0.03, "OI 急降（最低 3%）")):
        ev = events(d_oi <= d_oi.quantile(q))
        y = pd.Series(fwd(close, ev, 5, 65), index=ev)
        rows += describe(f"H2 {tag}・之後 60 分反轉", -np.sign(r15.reindex(ev)), y, split)
    ev = events(d_oi >= d_oi.quantile(0.99))
    y = pd.Series(fwd(close, ev, 5, 65), index=ev)
    rows += describe("H2 OI 暴增（最高 1%）・之後 60 分反轉", -np.sign(r15.reindex(ev)), y, split)

    # ---------------- H3 主動買賣力道
    buy = bars["taker_buy_volume"].rolling(15).sum()
    vol = bars["volume"].rolling(15).sum()
    share = (buy / vol).dropna()
    z = (share - share.rolling(1440).mean()) / share.rolling(1440).std()
    z = z.dropna()
    for th in (2.0, 3.0):
        mask = (z.abs() >= th)
        # 同一個 30 分鐘內只算第一次
        t = mask[mask].index
        keep, last = [], None
        for x in t:
            if last is None or x - last >= pd.Timedelta(minutes=30):
                keep.append(x)
                last = x
        ev = pd.DatetimeIndex(keep)
        y = pd.Series(fwd(close, ev, 1, 31), index=ev)
        rows += describe(f"H3 買賣力道 |z|≥{th:g}・之後 30 分順勢", np.sign(z.reindex(ev)), y, split)

    out = pd.DataFrame(rows)
    out.attrs["period"] = f"{close.index[0]:%Y-%m-%d} ~ {close.index[-1]:%Y-%m-%d}（後段 = {split:%Y-%m-%d} 之後）"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=730)
    a = ap.parse_args(argv)
    out = study(a.days)
    print(out.attrs["period"])
    show = out.copy()
    show["每次平均（未扣成本）"] = show["每次平均（未扣成本）"].map(lambda v: f"{v:+.3%}")
    show["勝率"] = show["勝率"].map(lambda v: f"{v:.0%}")
    show["t 值"] = show["t 值"].map(lambda v: f"{v:+.2f}")
    print(show.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
