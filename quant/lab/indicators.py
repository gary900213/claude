"""常見技術指標進場策略（研究用，一律用教科書預設參數，不調參）。

每個指標都做 1 分鐘與 5 分鐘兩種週期；出場規則統一：停損 2×ATR、停利 1.5 倍停損、
1 分鐘版最多抱 30 分鐘、5 分鐘版最多抱 60 分鐘（時段結束一律平倉）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .engine import Plan, Strategy, atr


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def signal_rsi(b):            # 反轉：RSI(14) < 30 做多、> 70 做空（剛進入超買超賣區時）
    r = rsi(b["close"])
    if r.iloc[-1] < 30 <= r.iloc[-2]:
        return 1
    if r.iloc[-1] > 70 >= r.iloc[-2]:
        return -1
    return 0


def signal_boll(b):           # 反轉：收盤跌破布林下軌做多、突破上軌做空（20, 2）
    c = b["close"]
    m, s = c.rolling(20).mean(), c.rolling(20).std()
    lo, hi = m - 2 * s, m + 2 * s
    if c.iloc[-1] < lo.iloc[-1] and c.iloc[-2] >= lo.iloc[-2]:
        return 1
    if c.iloc[-1] > hi.iloc[-1] and c.iloc[-2] <= hi.iloc[-2]:
        return -1
    return 0


def signal_macd(b):           # 順勢：MACD(12,26,9) 柱狀體翻正做多、翻負做空
    c = b["close"]
    macd = ema(c, 12) - ema(c, 26)
    h = macd - ema(macd, 9)
    if h.iloc[-1] > 0 >= h.iloc[-2]:
        return 1
    if h.iloc[-1] < 0 <= h.iloc[-2]:
        return -1
    return 0


def signal_ema(b):            # 順勢：EMA 9 上穿 EMA 21 做多、下穿做空
    c = b["close"]
    d = ema(c, 9) - ema(c, 21)
    if d.iloc[-1] > 0 >= d.iloc[-2]:
        return 1
    if d.iloc[-1] < 0 <= d.iloc[-2]:
        return -1
    return 0


def signal_kd(b):             # 反轉：KD(14,3,3) 在 20 以下黃金交叉做多、80 以上死亡交叉做空
    lo, hi = b["low"].rolling(14).min(), b["high"].rolling(14).max()
    k = (100 * (b["close"] - lo) / (hi - lo).replace(0, np.nan)).rolling(3).mean()
    d = k.rolling(3).mean()
    if k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2] and k.iloc[-1] < 20:
        return 1
    if k.iloc[-1] < d.iloc[-1] and k.iloc[-2] >= d.iloc[-2] and k.iloc[-1] > 80:
        return -1
    return 0


SIGNALS = {"RSI超買超賣": signal_rsi, "布林通道": signal_boll, "MACD": signal_macd,
           "均線交叉": signal_ema, "KD": signal_kd}


def make(label: str, fn, tf: int) -> type[Strategy]:
    class S(Strategy):
        name, version = f"{label}_{tf}分", "研究"
        warmup = 120 if tf == 1 else 300
        stop_atr, rr, max_hold = 2.0, 1.5, 30 if tf == 1 else 60

        def decide(self, bars, rng):
            t = bars.index[-1]
            if tf == 1:
                b = bars
            else:
                if (t.minute + 1) % tf:          # 只在 5 分鐘 K 棒收盤那一刻判斷
                    return None
                b = bars.resample(f"{tf}min", label="left", closed="left").agg(
                    {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
            if len(b) < 40:
                return None
            side = fn(b)
            if not side:
                return None
            c = float(bars["close"].iloc[-1])
            a = atr(b)
            if a <= 0:
                return None
            return Plan(side, c - side * self.stop_atr * a, c + side * self.rr * self.stop_atr * a, self.max_hold)
    S.__name__ = f"Ind_{fn.__name__}_{tf}"
    return S


INDICATOR_STRATEGIES = [make(k, f, tf) for tf in (1, 5) for k, f in SIGNALS.items()]
