"""用合成数据把整条流水线跑通（没有网络时用来自测；结果不代表真实市场）。

合成方式：每季度 EPS 随机增长，价格 = TTM EPS * PE，两种情形：
  random      log(PE) 是纯随机游走（无均值回归）。此时后续收益在构造上与 BBT 信号无关，
              报告里不应出现系统性差异，各档的差别只是随机波动——这是"无效对照"。
  mean_revert log(PE) 向 20 倍均值回归。此时"PE 过高后容易回落"是被构造进数据的，
              报告里应该能看到上破后收益偏低、下破后收益偏高——这是"有效对照"。
两个对照合起来，用来检验回测代码既不会凭空造出规律，也能识别出真实存在的规律。

用法：python bbt_demo.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from bbt_backtest import build_frame, make_report


def make_synthetic(ticker: str, seed: int, reversion: float, data_dir: str) -> None:
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2012-01-02", "2025-12-31")
    n = len(days)

    # 季度 EPS：每季度在上一季度基础上随机增长，发布日取每季度结束后约 30 天
    q_ends = pd.date_range("2011-12-31", "2025-12-31", freq="QE")
    eps_q = []
    e = 1.0
    for _ in q_ends:
        e *= 1.0 + rng.normal(0.02, 0.05)
        eps_q.append(e)
    rel_dates = (q_ends + pd.Timedelta(days=30)).normalize()
    eps_series = pd.Series(eps_q, index=rel_dates, name="eps")
    eps_series.index.name = "date"

    # TTM EPS 按生效日向前填充到每个交易日（与 bbt_core 的处理一致）
    ttm = eps_series.rolling(4).sum()
    ttm.index = ttm.index + pd.Timedelta(days=1)
    ttm = ttm.dropna()
    ttm_daily = ttm.reindex(ttm.index.union(days)).ffill().reindex(days)

    # log(PE) 均值回归
    logpe = np.empty(n)
    logpe[0] = np.log(20.0)
    for i in range(1, n):
        logpe[i] = logpe[i - 1] + reversion * (np.log(20.0) - logpe[i - 1]) + rng.normal(0, 0.012)
    price = (ttm_daily * np.exp(logpe)).bfill()

    d = Path(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"close": price.to_numpy(), "adj_close": price.to_numpy()}, index=pd.DatetimeIndex(days, name="date")).to_csv(
        d / f"{ticker}_prices.csv"
    )
    eps_series.to_csv(d / f"{ticker}_eps_q.csv", header=True)


def main() -> None:
    tickers = ["DEMO1", "DEMO2", "DEMO3"]
    scenarios = {
        "random": (0.0, "> **合成数据演示（无效对照）：** log(PE) 是纯随机游走，收益与信号无关。各档差异只是随机波动，不代表真实市场。"),
        "mean_revert": (0.01, "> **合成数据演示（有效对照）：** log(PE) 被构造成向 20 倍均值回归，所以上破后收益偏低、下破后收益偏高是数据里预设的，不代表真实市场。"),
    }
    out = Path("reports_demo")
    out.mkdir(exist_ok=True)
    for name, (rev, note) in scenarios.items():
        data_dir = f"data_demo_{name}"
        for i, t in enumerate(tickers):
            make_synthetic(t, seed=100 + i, reversion=rev, data_dir=data_dir)
        for mode in ("PE", "价格"):
            frames = {t: build_frame(t, mode, data_dir=data_dir) for t in tickers}
            report = make_report(frames, mode, title_note=note)
            path = out / f"{name}_{mode}.md"
            path.write_text(report, encoding="utf-8")
            print(f"已写入 {path}")


if __name__ == "__main__":
    main()
