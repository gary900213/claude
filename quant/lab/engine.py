"""短線交易實驗室：策略與紙上交易引擎（即時與回測共用同一套程式）。

以 1 分鐘 K 棒驅動：
- 每根 K 棒收盤時，先用這根的高低點檢查持倉的停損／停利（同一根都碰到時算停損，保守），
  再問策略要不要進場；進場價 = 下一根開盤價（即時版用收到訊號當下的市價，兩者幾乎相同）
- 成本：吃單手續費 + 滑價（每邊），預設照 OKX 一般用戶
- 每個策略各自獨立記帳，同一時間最多一筆持倉

策略規則改動時一定要改 version，並在 docs/lab/README.md 的實驗日誌寫下原因。
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

TAKER_FEE = 0.0005
MAKER_FEE = 0.0002
SLIPPAGE = 0.0001
SESSION_HOURS = (14,)     # 每天的交易時段（UTC 小時）；14:00–15:00 UTC = 台灣 22:00–23:00，美股開盤前後、一天波動最大
START_EQUITY = 10_000.0   # 每個策略的虛擬帳戶起始資金（USDT）
RISK_PER_TRADE = 0.01     # 每筆停損時最多虧帳戶的 1%
MAX_LEVERAGE = 3.0
NO_ENTRY_AFTER_MIN = 50   # 時段最後 10 分鐘不開新倉（避免進場幾分鐘就被強制平倉、白付手續費）


def atr(bars: pd.DataFrame, n: int = 14) -> float:
    h, lo, c = bars["high"].values, bars["low"].values, bars["close"].values
    prev = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - lo, np.maximum(abs(h - prev), abs(lo - prev)))
    return float(pd.Series(tr).tail(n).mean())


# ---------------------------------------------------------------- 策略

@dataclass
class Plan:
    side: int            # +1 做多 / -1 做空
    stop: float          # 停損價
    target: float        # 停利價
    max_bars: int        # 最多持有幾根
    limit: float | None = None   # 有值 = 用限價單在這個價位進場（掛單手續費）；沒值 = 下一根開盤市價進場
    tp_maker: bool = False       # 停利用限價單（掛單手續費）


class Strategy:
    name = "base"
    version = "v0"
    warmup = 120
    hours = SESSION_HOURS

    def decide(self, bars: pd.DataFrame, rng: np.random.Generator) -> Plan | None:
        raise NotImplementedError


class Breakout(Strategy):
    """A 突破追勢：收盤突破過去 N 根高點做多、跌破低點做空。"""
    name, version = "A_突破追勢", "v0"
    lookback, stop_atr, rr, max_hold = 30, 2.0, 1.5, 60

    def decide(self, bars, rng):
        prev = bars.iloc[-self.lookback - 1:-1]
        c = bars["close"].iloc[-1]
        a = atr(bars)
        if a <= 0:
            return None
        if c > prev["high"].max():
            return Plan(1, c - self.stop_atr * a, c + self.rr * self.stop_atr * a, self.max_hold)
        if c < prev["low"].min():
            return Plan(-1, c + self.stop_atr * a, c - self.rr * self.stop_atr * a, self.max_hold)
        return None


class VwapReversion(Strategy):
    """B VWAP 均值回歸：偏離 60 根 VWAP 超過 k 個標準差就反向，停利在 VWAP、停損同距離。"""
    name, version = "B_VWAP回歸", "v0"
    window, k, max_hold = 60, 2.5, 30

    def decide(self, bars, rng):
        w = bars.iloc[-self.window:]
        tp = (w["high"] + w["low"] + w["close"]) / 3
        vol = w["volume"].replace(0, np.nan)
        vwap = float((tp * vol).sum() / vol.sum()) if vol.sum() > 0 else float(tp.mean())
        dev = w["close"] - vwap
        sd = float(dev.std())
        c = float(w["close"].iloc[-1])
        if sd <= 0:
            return None
        z = (c - vwap) / sd
        dist = abs(c - vwap)
        if z < -self.k:
            return Plan(1, c - dist, vwap, self.max_hold)
        if z > self.k:
            return Plan(-1, c + dist, vwap, self.max_hold)
        return None


class RandomControl(Strategy):
    """C 隨機對照：平均每小時進場一次、方向隨機，停損停利同 A。"""
    name, version = "C_隨機對照", "v0.1"
    p, stop_atr, rr, max_hold = 1 / 60, 2.0, 1.5, 60

    def decide(self, bars, rng):
        if rng.random() > self.p:
            return None
        c = bars["close"].iloc[-1]
        a = atr(bars)
        side = 1 if rng.random() < 0.5 else -1
        return Plan(side, c - side * self.stop_atr * a, c + side * self.rr * self.stop_atr * a, self.max_hold)


class OpeningRange(Strategy):
    """D 開盤區間突破：交易時段前 15 分鐘的高低點當區間，之後收盤突破就順勢，停損在區間另一端，停利 1R，每天最多一筆。"""
    name, version = "D_開盤區間突破", "v1.1"
    range_min, rr, max_hold = 15, 1.0, 45

    def decide(self, bars, rng):
        t = bars.index[-1]
        start = t.floor("h")
        if t.minute < self.range_min:
            return None
        today = bars.loc[start:]
        rng_bars = today.iloc[:self.range_min]
        if len(rng_bars) < self.range_min:
            return None
        after = today.iloc[self.range_min:-1]
        hi, lo = rng_bars["high"].max(), rng_bars["low"].min()
        # 已經突破過（之前就收在區間外）就不再做，避免同一天重複
        if ((after["close"] > hi) | (after["close"] < lo)).any():
            return None
        c = bars["close"].iloc[-1]
        if c > hi:
            return Plan(1, lo, c + self.rr * (c - lo), self.max_hold)
        if c < lo:
            return Plan(-1, hi, c - self.rr * (hi - c), self.max_hold)
        return None


class VwapReversionMaker(VwapReversion):
    """E VWAP 回歸（掛單版）：同 B，但進場與停利都用限價單（掛單手續費 0.02%），停損仍是市價。"""
    name, version = "E_VWAP回歸掛單", "v1.1"

    def decide(self, bars, rng):
        p = super().decide(bars, rng)
        if p is None:
            return None
        p.limit = float(bars["close"].iloc[-1])
        p.tp_maker = True
        return p


class HalfHourFade(Strategy):
    """F 30 分鐘反轉：時段開始（14:00 UTC）時，若過去 30 分鐘漲跌超過 0.2% 就反向進場，抱到時段結束；停損 = 該 30 分鐘漲跌幅的 3 倍（至少 0.8%）。"""
    name, version = "F_30分反轉", "v2"
    thr, stop_mult, min_stop, max_hold = 0.002, 3.0, 0.008, 58
    maker = False

    def decide(self, bars, rng):
        t = bars.index[-1]
        if t.minute != 0:
            return None
        ref = bars.loc[:t - pd.Timedelta(minutes=30)]
        if ref.empty:
            return None
        c = float(bars["close"].iloc[-1])
        move = c / float(ref["close"].iloc[-1]) - 1
        if abs(move) < self.thr:
            return None
        side = -1 if move > 0 else 1
        dist = max(abs(move) * self.stop_mult, self.min_stop) * c
        p = Plan(side, c - side * dist, c + side * 10 * dist, self.max_hold)
        if self.maker:
            p.limit = c
        return p


class HalfHourFadeMaker(HalfHourFade):
    """G 30 分鐘反轉（掛單版）：同 F，但進場用限價單掛在訊號價（掛單手續費），沒成交就不做。"""
    name, version = "G_30分反轉掛單", "v2"
    maker = True


# A、B 在 v2 退役（365 天前後兩段都輸、輸得比隨機還多）；程式保留供回測對照
STRATEGIES = [RandomControl, OpeningRange, VwapReversionMaker, HalfHourFade, HalfHourFadeMaker]


# ---------------------------------------------------------------- 紙上交易帳戶

@dataclass
class Position:
    side: int
    entry: float
    stop: float
    target: float
    max_bars: int
    opened: pd.Timestamp
    notional: float = 0.0
    bars_held: int = 0
    fee_in: float = TAKER_FEE + SLIPPAGE
    tp_maker: bool = False


@dataclass
class Book:
    strategy: Strategy
    rng: np.random.Generator
    pos: Position | None = None
    pending: Plan | None = None
    trades: list = field(default_factory=list)
    equity: float = START_EQUITY

    def _close(self, t, px, why):
        p = self.pos
        gross = p.side * (px / p.entry - 1)
        fee_out = MAKER_FEE if (why == "停利" and p.tp_maker) else TAKER_FEE + SLIPPAGE
        cost = p.fee_in + fee_out
        pnl = p.notional * (gross - cost)          # 以 USDT 計，手續費與滑價都按名目金額扣
        fee = p.notional * cost
        self.equity += pnl
        self.trades.append({"strategy": self.strategy.name, "version": self.strategy.version,
                            "side": "多" if p.side > 0 else "空", "opened": p.opened, "closed": t,
                            "entry": p.entry, "exit": px, "gross": gross, "net": gross - cost,
                            "risk": abs(p.entry - p.stop) / p.entry, "result": why, "bars": p.bars_held,
                            "notional": p.notional, "pnl": pnl, "fee": fee, "equity_after": self.equity})
        self.pos = None

    def on_bar(self, bars: pd.DataFrame) -> None:
        """bars 的最後一根是剛收盤的 K 棒。"""
        bar = bars.iloc[-1]
        t = bars.index[-1]
        # 1) 上一根的訊號，用這一根的開盤價進場
        if self.pending is not None and self.pos is None:
            pl = self.pending
            if pl.limit is not None:
                # 限價單：這一根價格「穿過」掛單價才算成交（剛好碰到不算，保守）
                filled = bar["low"] < pl.limit if pl.side > 0 else bar["high"] > pl.limit
                if filled:
                    o = min(pl.limit, float(bar["open"])) if pl.side > 0 else max(pl.limit, float(bar["open"]))
                    risk = abs(pl.stop - o) / o
                    notional = min(self.equity * RISK_PER_TRADE / risk, self.equity * MAX_LEVERAGE) if risk > 0 else 0.0
                    self.pos = Position(pl.side, o, pl.stop, pl.target, pl.max_bars, t, notional,
                                        fee_in=MAKER_FEE, tp_maker=pl.tp_maker)
            else:
                o = float(bar["open"])
                shift = o - float(bars["close"].iloc[-2])  # 跳動時停損停利跟著平移，維持原本的距離
                risk = abs(pl.stop - float(bars["close"].iloc[-2])) / o
                notional = min(self.equity * RISK_PER_TRADE / risk, self.equity * MAX_LEVERAGE) if risk > 0 else 0.0
                self.pos = Position(pl.side, o, pl.stop + shift, pl.target + shift, pl.max_bars, t, notional,
                                    tp_maker=pl.tp_maker)
        self.pending = None
        # 2) 用這一根的高低點檢查出場
        if self.pos is not None:
            p = self.pos
            p.bars_held += 1
            hit_sl = bar["low"] <= p.stop if p.side > 0 else bar["high"] >= p.stop
            hit_tp = bar["high"] >= p.target if p.side > 0 else bar["low"] <= p.target
            if hit_sl:
                self._close(t, p.stop, "停損")
            elif hit_tp:
                self._close(t, p.target, "停利")
            elif p.bars_held >= p.max_bars:
                self._close(t, float(bar["close"]), "時間到")
        # 3) 沒有持倉時問策略要不要進場（下一根開盤執行）
        in_session = t.hour in self.strategy.hours and t.minute < NO_ENTRY_AFTER_MIN
        if self.pos is None and len(bars) >= self.strategy.warmup and in_session:
            self.pending = self.strategy.decide(bars, self.rng)

    def flush(self, t, px) -> None:
        if self.pos is not None:
            self._close(t, px, "結束平倉")


def summarize(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    g = trades.groupby("strategy")
    out = pd.DataFrame({
        "筆數": g.size(),
        "勝率": g["net"].apply(lambda x: (x > 0).mean()),
        "每筆淨報酬": g["net"].mean(),
        "每筆毛報酬（未扣成本）": g["gross"].mean(),
        "每筆期望值（R）": g.apply(lambda d: (d["net"] / d["risk"]).mean()),
        "累計淨報酬（1 倍）": g["net"].sum(),
    })
    return out
