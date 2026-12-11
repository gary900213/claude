import numpy as np
import pandas as pd

from quant.lab.engine import Book, Plan, Strategy, TAKER_FEE, SLIPPAGE


class OneShot(Strategy):
    name, version, warmup, hours = "T", "t", 2, tuple(range(24))

    def __init__(self, plan):
        self.plan, self.used = plan, False

    def decide(self, bars, rng):
        if self.used:
            return None
        self.used = True
        return self.plan


def _bars(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="1min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx, dtype=float)


def _run(strategy, rows):
    b = Book(strategy, np.random.default_rng(0))
    bars = _bars(rows)
    for i in range(1, len(bars) + 1):
        b.on_bar(bars.iloc[:i])
    return b


def test_enter_next_open_and_take_profit():
    # 第 2 根收盤 100 時發訊號（做多，停損 98、停利 103）；第 3 根開盤 101 進場 → 停損停利平移 +1
    rows = [[100, 100, 100, 100, 1], [100, 100, 100, 100, 1], [101, 101.5, 100.5, 101, 1],
            [101, 104.5, 100.5, 104, 1]]
    b = _run(OneShot(Plan(1, 98, 103, 10)), rows)
    t = b.trades[0]
    assert t["entry"] == 101 and t["exit"] == 104 and t["result"] == "停利"
    assert np.isclose(t["net"], 104 / 101 - 1 - 2 * (TAKER_FEE + SLIPPAGE))


def test_stop_wins_when_both_hit_same_bar():
    rows = [[100, 100, 100, 100, 1], [100, 100, 100, 100, 1], [100, 100, 100, 100, 1],
            [100, 104, 97, 100, 1]]
    b = _run(OneShot(Plan(1, 98, 103, 10)), rows)
    assert b.trades[0]["result"] == "停損" and b.trades[0]["exit"] == 98


def test_time_stop():
    rows = [[100, 100, 100, 100, 1]] * 2 + [[100, 100.5, 99.5, 100, 1]] * 4
    b = _run(OneShot(Plan(-1, 105, 95, 2)), rows)
    assert b.trades[0]["result"] == "時間到" and b.trades[0]["bars"] == 2


def test_position_sizing_and_equity():
    from quant.lab.engine import START_EQUITY, RISK_PER_TRADE
    rows = [[100, 100, 100, 100, 1], [100, 100, 100, 100, 1], [100, 100, 100, 100, 1],
            [100, 100.5, 97, 98, 1]]
    b = _run(OneShot(Plan(1, 98, 103, 10)), rows)   # 停損距離 2% → 名目 = 10000×1%/2% = 5000
    t = b.trades[0]
    assert np.isclose(t["notional"], START_EQUITY * RISK_PER_TRADE / 0.02)
    assert np.isclose(b.equity, START_EQUITY + t["pnl"]) and t["pnl"] < -START_EQUITY * RISK_PER_TRADE


def test_limit_order_needs_trade_through():
    from quant.lab.engine import MAKER_FEE
    # 限價買 100：下一根最低剛好 100 → 不成交；再下一根跌到 99.9 → 成交
    p = Plan(1, 98, 102, 10, limit=100.0, tp_maker=True)
    rows = [[100, 100, 100, 100, 1], [100, 100, 100, 100, 1], [100.5, 101, 100, 100.5, 1]]
    b = _run(OneShot(p), rows)
    assert b.pos is None and not b.trades           # 剛好碰到不算成交
    p2 = Plan(1, 98, 102, 10, limit=100.0, tp_maker=True)
    rows2 = [[100, 100, 100, 100, 1], [100, 100, 100, 100, 1], [100.5, 101, 99.9, 100.5, 1],
             [100.5, 102.5, 100.2, 102, 1]]
    b2 = _run(OneShot(p2), rows2)
    t = b2.trades[0]
    assert t["entry"] == 100.0 and t["result"] == "停利"
    assert np.isclose(t["net"], 102 / 100 - 1 - 2 * MAKER_FEE)   # 進出都是掛單手續費
