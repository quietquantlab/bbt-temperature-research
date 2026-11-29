"""数据下载与本地缓存（需要联网和 yfinance，在你自己的电脑上运行）。

用法：
    pip install yfinance pandas numpy
    python bbt_fetch.py AAPL MSFT NVDA KO JPM GOOGL
    python bbt_fetch.py AAPL --refresh        # 强制重新下载

缓存文件（data/ 目录）：
    {TICKER}_prices.csv   列：date, close（未做分红调整）, adj_close（分红复权，用于算收益）
    {TICKER}_eps_q.csv    列：date, eps   （各季度每股收益，按财报发布日索引）

想换用别的 EPS 来源（例如 SEC EDGAR 的 GAAP 摊薄 EPS）：直接把同格式的
{TICKER}_eps_q.csv 放进 data/，本脚本发现已有文件就不会覆盖（除非加 --refresh）。

注意：yfinance 的 EPS 多半是"调整后"口径，和 TradingView 的 GAAP 摊薄 EPS 可能有差异。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

DEFAULT_TICKERS = ["AAPL", "MSFT", "NVDA", "KO", "JPM", "GOOGL"]


def fetch_prices(ticker: str, start: str = "2010-01-01") -> pd.DataFrame:
    import yfinance as yf

    df = yf.Ticker(ticker).history(start=start, auto_adjust=False)
    if df is None or df.empty:
        raise RuntimeError(f"{ticker}: 没有取到价格数据")
    idx = pd.to_datetime(df.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    out = pd.DataFrame(
        {"close": df["Close"].to_numpy(), "adj_close": df["Adj Close"].to_numpy()},
        index=idx.normalize(),
    )
    out.index.name = "date"
    out = out[~out.index.duplicated(keep="last")].sort_index().dropna()
    return out


def fetch_quarterly_eps(ticker: str, limit: int = 60) -> pd.Series:
    import yfinance as yf

    ed = yf.Ticker(ticker).get_earnings_dates(limit=limit)
    if ed is None or ed.empty:
        raise RuntimeError(f"{ticker}: 没有取到财报日期/EPS")
    col = "Reported EPS"
    if col not in ed.columns:
        raise RuntimeError(f"{ticker}: 返回的列里没有 {col!r}，实际列为 {list(ed.columns)}")
    s = ed[col].dropna().astype(float)
    idx = pd.to_datetime(s.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s.index.name = "date"
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s.name = "eps"
    return s


def ensure_cached(ticker: str, data_dir: str = "data", refresh: bool = False) -> None:
    d = Path(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    pf = d / f"{ticker}_prices.csv"
    ef = d / f"{ticker}_eps_q.csv"
    if refresh or not pf.exists():
        fetch_prices(ticker).to_csv(pf)
        print(f"{ticker}: 价格已保存 -> {pf}")
    else:
        print(f"{ticker}: 使用已有价格缓存 {pf}")
    if refresh or not ef.exists():
        try:
            fetch_quarterly_eps(ticker).to_csv(ef, header=True)
            print(f"{ticker}: 季度 EPS 已保存 -> {ef}")
        except Exception as exc:  # EPS 失败不影响价格版
            print(f"{ticker}: 季度 EPS 获取失败（价格版仍可用）：{exc}", file=sys.stderr)
    else:
        print(f"{ticker}: 使用已有 EPS 缓存 {ef}")


def main() -> None:
    ap = argparse.ArgumentParser(description="下载并缓存美股日线与季度 EPS")
    ap.add_argument("tickers", nargs="*", default=DEFAULT_TICKERS)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    for t in args.tickers:
        try:
            ensure_cached(t.upper(), args.data_dir, args.refresh)
        except Exception as exc:
            print(f"{t}: 失败：{exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
