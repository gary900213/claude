"""短線交易實驗室的執行入口。

    python -m quant.lab.run live --minutes 60     # 即時紙上交易（OKX 公開數據，1 分鐘 K 棒）
    python -m quant.lab.run live --minutes 66 --since "2026-12-17 13:55"   # 中途中斷後重啟並補跑
    python -m quant.lab.run backtest --days 90    # 用幣安歷史 1 分鐘數據回測同一套策略
    python -m quant.lab.run report                # 重新產生 docs/lab/README.md

迭代規則（避免把 1 小時的運氣當成規律）：
1. 每天的即時 1 小時只用來「前推驗證」，不拿來調參數
2. 修改策略前，先在歷史 90 天回測驗證（扣成本後要比原版好、也要贏過隨機對照）
3. 任何修改都要改 version，並在 data/lab/journal.md 記下：改了什麼、為什麼、回測結果
4. 試過但沒採用的想法也要記錄（避免試到剛好有一個好看）
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from ..history import KLINE_COLS, fetch_archive, read_csv_from_zip  # noqa: E402
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from btc_daily import charts as _style  # noqa: E402,F401 - 共用圖表樣式與中文字型
from .engine import START_EQUITY, STRATEGIES, Book, summarize  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "lab"
DOCS = ROOT / "docs" / "lab"
OKX = "https://www.okx.com/api/v5/market"
INST = "BTC-USDT-SWAP"


# ---------------------------------------------------------------- 數據

def okx_candles(limit: int = 300) -> pd.DataFrame:
    """OKX 已收盤的 1 分鐘 K 棒（最多 300 根）。"""
    r = requests.get(f"{OKX}/candles", params={"instId": INST, "bar": "1m", "limit": limit}, timeout=15)
    r.raise_for_status()
    rows = [x for x in r.json()["data"] if x[8] == "1"]  # 只要已收盤的
    df = pd.DataFrame([[int(x[0]), *map(float, x[1:6])] for x in rows],
                      columns=["ts", "open", "high", "low", "close", "volume"])
    df.index = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
    return df.sort_index()


def okx_spread() -> float | None:
    try:
        d = requests.get(f"{OKX}/ticker", params={"instId": INST}, timeout=10).json()["data"][0]
        bid, ask = float(d["bidPx"]), float(d["askPx"])
        return (ask - bid) / ((ask + bid) / 2)
    except Exception:  # noqa: BLE001
        return None


def binance_1m(days: int) -> pd.DataFrame:
    today = pd.Timestamp.now(tz="UTC").date()
    start = date.fromordinal(today.toordinal() - days - 1).replace(day=1)
    blobs = fetch_archive("monthly/klines/BTCUSDT/1m/BTCUSDT-1m-{y}-{m:02d}.zip",
                          "daily/klines/BTCUSDT/1m/BTCUSDT-1m-{d}.zip", start, today)
    df = pd.concat([read_csv_from_zip(b, KLINE_COLS) for b in blobs], ignore_index=True)
    df.index = pd.to_datetime(df["open_time"].astype("int64"), unit="ms", utc=True)
    df = df[~df.index.duplicated()].sort_index()[["open", "high", "low", "close", "volume"]].astype(float)
    return df[df.index >= df.index[-1] - pd.Timedelta(days=days)]


# ---------------------------------------------------------------- 回測

def run_books(bars: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """逐日模擬交易時段：每天只跑「時段前 2 小時（暖機）＋ 時段本身」，時段結束時強制平倉。"""
    books = [Book(S(), np.random.default_rng(seed)) for S in STRATEGIES]
    hours = sorted({h for S in STRATEGIES for h in S.hours})
    w = max(S.warmup for S in STRATEGIES) + 5
    for day in sorted(set(bars.index.normalize())):
        s0 = day + pd.Timedelta(hours=hours[0])
        s1 = day + pd.Timedelta(hours=hours[-1] + 1)
        seg = bars.loc[s0 - pd.Timedelta(minutes=w): s1 - pd.Timedelta(minutes=1)]
        if len(seg) < w + 30:
            continue
        for b in books:
            b.pending = None
        first = int(np.searchsorted(seg.index, s0))
        for i in range(first, len(seg)):
            window = seg.iloc[max(0, i - w + 1): i + 1]
            for b in books:
                b.on_bar(window)
        for b in books:
            b.flush(seg.index[-1], float(seg["close"].iloc[-1]))
    return pd.DataFrame([t for b in books for t in b.trades])


def cmd_backtest(days: int) -> int:
    bars = binance_1m(days)
    print(f"[lab] 回測 {bars.index[0]:%Y-%m-%d} ~ {bars.index[-1]:%Y-%m-%d}，{len(bars):,} 根 1 分鐘 K 棒", flush=True)
    t = run_books(bars)
    DATA.mkdir(parents=True, exist_ok=True)
    t.to_csv(DATA / "backtest_trades.csv.gz", index=False, float_format="%.6g")
    split = bars.index[-1] - pd.Timedelta(days=90)
    t["期間"] = np.where(pd.to_datetime(t["opened"], utc=True) < split, "前段（選策略用）", "後段（最近 90 天，驗證用）")
    rows = []
    for (per, name), g in t.groupby(["期間", "strategy"]):
        s = summarize(g).iloc[0]
        days_n = (split - bars.index[0]).days if per.startswith("前") else 90
        eq = START_EQUITY + g["pnl"].sum()
        rows.append({"期間": per, "策略": name, **s.to_dict(),
                     "帳戶損益（USDT）": g["pnl"].sum(), "手續費合計（USDT）": g["fee"].sum(),
                     "每月約交易": len(g) / days_n * 30})
    out = pd.DataFrame(rows)
    out.to_csv(DATA / "backtest_summary.csv", index=False, float_format="%.6g")
    period = f"{bars.index[0]:%Y-%m-%d} ~ {bars.index[-1]:%Y-%m-%d}（後段 = {split:%Y-%m-%d} 之後）"
    (DATA / "backtest_period.txt").write_text(period, encoding="utf-8")
    print(out.round(4).to_string())
    cmd_report()
    return 0


# ---------------------------------------------------------------- 即時紙上交易

ACCOUNTS = DATA / "accounts.json"


def load_accounts() -> dict:
    return json.loads(ACCOUNTS.read_text(encoding="utf-8")) if ACCOUNTS.exists() else {}


def cmd_live(minutes: int, since: str | None = None) -> int:
    """since（UTC，例如 "2026-12-17 13:55"）：中途重啟用。since 之後已收盤的 K 棒會先逐根重播，
    再接著即時跑到 since + minutes，結果等同從 since 開始不中斷地跑。"""
    rng_seed = int(datetime.now(timezone.utc).strftime("%Y%m%d"))
    books = [Book(S(), np.random.default_rng(rng_seed)) for S in STRATEGIES]
    acc = load_accounts()
    for b in books:  # 虛擬帳戶的淨值逐日延續
        b.equity = float(acc.get(b.strategy.name, START_EQUITY))
    bars = okx_candles(300)
    start = (datetime.strptime(since, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
             if since else datetime.now(timezone.utc))
    end = start + timedelta(minutes=minutes)
    spreads = []
    replay = bars[bars.index >= pd.Timestamp(start)]
    bars = bars[bars.index < pd.Timestamp(start)]
    print(f"[lab] 即時紙上交易開始 {start:%Y-%m-%d %H:%M} UTC，{minutes} 分鐘；暖機 {len(bars)} 根"
          + (f"；補跑 {len(replay)} 根" if len(replay) else ""), flush=True)

    def feed(new):
        nonlocal bars
        new = new[new.index > bars.index[-1]]
        for t, row in new.iterrows():
            bars = pd.concat([bars, row.to_frame().T.astype(float)]).tail(400)
            for b in books:
                before = (b.pos is not None, len(b.trades))
                b.on_bar(bars)
                after = (b.pos is not None, len(b.trades))
                if after != before:
                    state = "持倉中" if b.pos else "空手"
                    print(f"[lab] {t:%H:%M} {b.strategy.name}：{state}，已完成 {len(b.trades)} 筆", flush=True)

    feed(replay[replay.index < pd.Timestamp(end)])
    while datetime.now(timezone.utc) < end:
        now = time.time()
        time.sleep(max(1.0, 60 - now % 60 + 3))  # 每分鐘收盤後 3 秒抓一次
        try:
            new = okx_candles(5)
        except Exception as e:  # noqa: BLE001 - 網路偶發錯誤不中斷
            print(f"[lab] 抓資料失敗：{e}", flush=True)
            continue
        feed(new[new.index < pd.Timestamp(end)])
        sp = okx_spread()
        if sp is not None:
            spreads.append(sp)
    last_t, last_px = bars.index[-1], float(bars["close"].iloc[-1])
    for b in books:
        b.flush(last_t, last_px)
    trades = pd.DataFrame([t for b in books for t in b.trades])
    DATA.mkdir(parents=True, exist_ok=True)
    session = f"{start:%Y-%m-%d %H:%M}"
    if not trades.empty:
        trades.insert(0, "session", session)
        path = DATA / "live_trades.csv"
        trades.to_csv(path, mode="a", header=not path.exists(), index=False, float_format="%.6g")
    move = last_px / float(bars.loc[bars.index >= pd.Timestamp(start)].iloc[0]["open"]) - 1 \
        if (bars.index >= pd.Timestamp(start)).any() else float("nan")
    acc.update({b.strategy.name: round(b.equity, 4) for b in books})
    ACCOUNTS.write_text(json.dumps(acc, ensure_ascii=False, indent=2), encoding="utf-8")
    eq = pd.DataFrame([{"session": session, "strategy": b.strategy.name, "version": b.strategy.version,
                        "equity": round(b.equity, 2), "trades": len(b.trades)} for b in books])
    ep = DATA / "equity.csv"
    eq.to_csv(ep, mode="a", header=not ep.exists(), index=False)
    srow = pd.DataFrame([{"session": session, "minutes": minutes, "trades": len(trades),
                          "btc_move": move, "spread_median": float(np.median(spreads)) if spreads else np.nan,
                          "versions": ";".join(f"{S.name}={S.version}" for S in STRATEGIES)}])
    sp = DATA / "sessions.csv"
    srow.to_csv(sp, mode="a", header=not sp.exists(), index=False, float_format="%.6g")
    print(f"[lab] 結束：{len(trades)} 筆；BTC 這段時間 {move:+.2%}；中位買賣價差 "
          f"{(np.median(spreads) if spreads else float('nan')):.4%}", flush=True)
    if not trades.empty:
        print(summarize(trades).to_string())
    cmd_report()
    return 0


# ---------------------------------------------------------------- 報告

def pct(x):
    return "—" if pd.isna(x) else f"{x:+.3%}"


def fmt(s: pd.DataFrame) -> pd.DataFrame:
    s = s.copy()
    for c in ["每筆淨報酬", "每筆毛報酬（未扣成本）", "累計淨報酬（1 倍）"]:
        s[c] = s[c].map(pct)
    s["勝率"] = s["勝率"].map(lambda v: f"{v:.0%}")
    s["每筆期望值（R）"] = s["每筆期望值（R）"].map(lambda v: f"{v:+.3f}")
    return s


def cmd_report() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    lines = ["# 短線交易實驗室", "",
             "每天 1 小時用 OKX 即時 1 分鐘數據做紙上交易（前推驗證）；修改策略一律先用幣安歷史 1 分鐘數據回測。",
             "成本：吃單手續費 0.05% ＋ 滑價 0.01%（每邊），來回約 0.12%。", "",
             "## 目前的策略版本", ""]
    lines += [f"- **{S.name}** `{S.version}`：{(S.__doc__ or '').strip()}" for S in STRATEGIES]
    ep = DATA / "equity.csv"
    lines += ["", f"## 虛擬帳戶水位（每個策略起始 {START_EQUITY:,.0f} USDT，每筆最多虧 1%，槓桿上限 3 倍，已扣手續費）", ""]
    if ep.exists():
        eq = pd.read_csv(ep)
        last = eq.groupby("strategy").tail(1).set_index("strategy")
        tab = pd.DataFrame({"目前淨值（USDT）": last["equity"].map(lambda v: f"{v:,.2f}"),
                            "累計損益": (last["equity"] - START_EQUITY).map(lambda v: f"{v:+,.2f}"),
                            "報酬率": (last["equity"] / START_EQUITY - 1).map(lambda v: f"{v:+.2%}"),
                            "策略版本": last["version"]})
        lines += [tab.to_markdown(), ""]
        fig, ax = plt.subplots(figsize=(10, 4))
        for (name, g), color in zip(eq.groupby("strategy"), ["#52514e", "#2a78d6", "#eb6834", "#1a9e5a", "#9b59b6"]):
            ax.plot(range(len(g)), g["equity"].values, marker="o", ms=3, lw=1.6, color=color, label=name)
        ax.axhline(START_EQUITY, color="#52514e", lw=0.8, ls="--")
        ax.set_title("虛擬帳戶淨值（每個點 = 一次交易時段結束）")
        ax.set_xlabel("第幾個時段")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.legend(frameon=False, loc="upper left")
        fig.tight_layout()
        fig.savefig(DOCS / "equity.png", dpi=130)
        plt.close(fig)
        lines += ["![虛擬帳戶淨值](equity.png)", ""]
    else:
        lines += ["還沒有紀錄。", ""]
    lt = DATA / "live_trades.csv"
    lines += ["## 即時紙上交易（累計）", ""]
    if lt.exists():
        t = pd.read_csv(lt)
        lines += [fmt(summarize(t)).to_markdown(), "",
                  f"共 {t['session'].nunique()} 個時段。樣本很小時，這裡的數字主要是運氣。", ""]
        ses = pd.read_csv(DATA / "sessions.csv")
        ses["btc_move"] = ses["btc_move"].map(pct)
        ses["spread_median"] = ses["spread_median"].map(lambda v: "—" if pd.isna(v) else f"{v:.4%}")
        lines += ["最近的時段：", "", ses.tail(10).iloc[::-1].to_markdown(index=False), ""]
    else:
        lines += ["還沒有即時交易紀錄。", ""]
    bs = DATA / "backtest_summary.csv"
    lines += ["## 歷史回測（同一套策略）", ""]
    if bs.exists():
        period = (DATA / "backtest_period.txt").read_text(encoding="utf-8") if (DATA / "backtest_period.txt").exists() else ""
        b = pd.read_csv(bs)
        b = fmt(b.set_index(["期間", "策略"]))
        b["帳戶損益（USDT）"] = b["帳戶損益（USDT）"].map(lambda v: f"{v:+,.0f}")
        b["手續費合計（USDT）"] = b["手續費合計（USDT）"].map(lambda v: f"{v:,.0f}")
        b["每月約交易"] = b["每月約交易"].map(lambda v: f"{v:.0f}")
        lines += [f"期間：{period}。每個策略都從 {START_EQUITY:,.0f} USDT 開始，每筆最多虧 1%。", "",
                  b.reset_index().to_markdown(index=False), ""]
    j = DATA / "journal.md"
    lines += ["## 實驗日誌", ""]
    lines += [j.read_text(encoding="utf-8")] if j.exists() else ["（尚無）"]
    (DOCS / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="短線交易實驗室")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("live")
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--since", help="中途重啟：原本的開始時間（UTC，\"YYYY-MM-DD HH:MM\"），之前錯過的 K 棒會補跑")
    p = sub.add_parser("backtest")
    p.add_argument("--days", type=int, default=365)
    sub.add_parser("report")
    a = ap.parse_args(argv)
    if a.cmd == "live":
        return cmd_live(a.minutes, a.since)
    if a.cmd == "backtest":
        return cmd_backtest(a.days)
    return cmd_report()


if __name__ == "__main__":
    sys.exit(main())
