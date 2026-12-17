"""延伸研究：「只做大波動日」與「拉長持倉（1 小時～1 天）」。

事前寫下的假設（2026-12-17，跑之前寫好，不因結果修改）：
S1 大波動反轉：14:00 UTC 時，過去 30 分鐘漲跌幅 |move| ≥ 門檻（0.2/0.3/0.4/0.6%），反向進場。
   持有 1/4/8/24 小時（時間到出場）。問題：門檻拉高，每筆毛報酬會不會明顯大於成本？
S2 拉長持倉的動能：14:00 UTC 時，看過去 N 小時（4/24/72）的漲跌方向，順勢進場，持有 1/4/8/24 小時。
S3 拉長持倉的反轉：同 S2 但反向（檢查是不是反過來才有效；只是對照，不單獨挑最好的）。

判斷標準（跟之前一樣）：前段（較早）與後段（最近 180 天）都要同方向，
且每筆毛報酬要明顯大於成本：吃單來回約 0.12%；進場掛單、出場吃單約 0.09%。
因為一次測了很多組，單一組 t 值 2 左右不算數，要前後段都站得住才行。

    python -m quant.lab.swing_study --days 730
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from .flow_study import load_1m

BACK_DAYS = 180
HOUR = 14
HOLDS_H = (1, 4, 8, 24)
FADE_THR = (0.002, 0.003, 0.004, 0.006)
LOOKBACK_H = (4, 24, 72)
COST_TAKER = 0.0012
COST_MAKER_IN = 0.0009


def stats(r: pd.Series, split: pd.Timestamp) -> dict:
    out = {}
    for per, g in (("前段", r[r.index < split]), ("後段", r[r.index >= split])):
        g = g.dropna()
        n = len(g)
        out[f"{per}次數"] = n
        out[f"{per}毛報酬"] = g.mean() if n else np.nan
        out[f"{per}t"] = g.mean() / g.std() * np.sqrt(n) if n > 2 and g.std() > 0 else np.nan
    g = r.dropna()
    out["全部毛報酬"] = g.mean()
    out["全部勝率"] = (g > 0).mean()
    out["扣吃單成本後"] = g.mean() - COST_TAKER
    return out


def study(days_n: int) -> pd.DataFrame:
    close = load_1m(days_n)["close"]
    split = close.index[-1] - pd.Timedelta(days=BACK_DAYS)
    days = pd.DatetimeIndex(sorted(set(close.index.normalize())))
    t0 = days + pd.Timedelta(hours=HOUR)
    t0 = t0[t0.isin(close.index)]
    # 14:00 那根 K 棒收盤才知道訊號 → 用 14:00 收盤價當決策價，下一分鐘（14:01 收盤）附近成交；
    # 這裡保守用 t0+1 分鐘的收盤當進場價。
    px = lambda t: close.reindex(t).values  # noqa: E731
    c0 = px(t0)
    entry = px(t0 + pd.Timedelta(minutes=1))
    move30 = c0 / px(t0 - pd.Timedelta(minutes=30)) - 1
    rows = []
    for h in HOLDS_H:
        fwd = pd.Series(px(t0 + pd.Timedelta(hours=h, minutes=1)) / entry - 1, index=t0)
        for thr in FADE_THR:
            sig = pd.Series(np.where(np.abs(move30) >= thr, -np.sign(move30), np.nan), index=t0)
            rows.append({"假設": "S1 大波動反轉", "條件": f"|30分|≥{thr:.1%}", "持有": f"{h}h",
                         **stats(sig * fwd, split)})
        for lb in LOOKBACK_H:
            mom = np.sign(c0 / px(t0 - pd.Timedelta(hours=lb)) - 1)
            for name, s in (("S2 動能（順勢）", mom), ("S3 反轉（逆勢）", -mom)):
                rows.append({"假設": name, "條件": f"過去{lb}h", "持有": f"{h}h",
                             **stats(pd.Series(s, index=t0) * fwd, split)})
        rows.append({"假設": "對照：一律做多", "條件": "-", "持有": f"{h}h",
                     **stats(fwd, split)})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=730)
    a = ap.parse_args(argv)
    df = study(a.days)
    pd.set_option("display.width", 250, "display.max_rows", 200)
    fmt = df.copy()
    for c in fmt.columns:
        if "報酬" in c or "成本" in c or "勝率" in c:
            fmt[c] = fmt[c].map(lambda x: f"{x:+.3%}" if "勝率" not in c else f"{x:.0%}")
        elif c.endswith("t"):
            fmt[c] = fmt[c].map(lambda x: f"{x:+.2f}")
    print(fmt.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
