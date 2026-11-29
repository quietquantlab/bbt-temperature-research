"""样本外检验：用 2011-2018 的价格数据算每只标的的"均值回归/趋势延续"特质，
用这个分类去预测 2019-2026 这段 BBT 超买/超卖信号的表现，而不是像 bbt_backtest.py 里
TICKER_CATEGORY 那样手工按行业贴标签。

核心问题（用户提出的）：手工按行业分"防御/价值 vs 成长/动量"算不算循环论证？
——如果分类标准本身就是从同一段被拿来验证信号的历史数据里挑出来的，那"分类后信号变显著"
没有说服力。这里改成：分类用 2011-2018（训练期）算，验证用 2019-2026（样本外、训练期算
分类时完全没看过的数据），避免这个问题。

用法（先跑过 bbt_fetch.py 和 bbt_backtest.py，需要 data/ 下已有缓存）：
    python bbt_oos_classify.py                 # 用 bbt_backtest.TICKER_CATEGORY 里的全部标的
    python bbt_oos_classify.py --train-end 2018-12-31 --test-start 2019-01-01
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from bbt_backtest import (
    HORIZONS,
    MIN_EVENTS,
    TICKER_CATEGORY,
    _significance_rows,
    archive_before_overwrite,
    build_frame,
    to_markdown,
)


def lag1_autocorr(returns: np.ndarray, block: int = 1) -> float:
    """收益率的 1 阶自相关，收益率先按 block 个交易日聚合（不重叠）再算。

    block=1（日频）几乎所有股票都是弱负自相关——这是买卖价差造成的微观结构噪音
    （bid-ask bounce），在任何流动性正常的股票上都存在，和我们关心的"这只股票是不是
    会在几周到几月的尺度上均值回归"是两件不同尺度的事。BBT 用的是 20 根日/周/月线的
    布林带，关心的是几周到几月的持续性，所以这里默认把日收益聚合成 block=20（约一个月）
    的不重叠区块收益，再算这些区块收益之间的自相关，尺度上才和信号本身对得上。
    """
    r = returns[~np.isnan(returns)]
    if block > 1:
        n_blocks = len(r) // block
        if n_blocks < 20:  # 区块太少，自相关估计不可靠
            return np.nan
        r = np.array([r[i * block : (i + 1) * block].sum() for i in range(n_blocks)])
    if len(r) < 20:
        return np.nan
    return float(np.corrcoef(r[:-1], r[1:])[0, 1])


def hurst_rs(returns: np.ndarray, min_window: int = 10) -> float:
    """经典 R/S（Rescaled Range）法估计 Hurst 指数。H<0.5 偏均值回归，H>0.5 偏趋势延续，H≈0.5 随机游走。

    把序列切成不同长度 n 的不重叠窗口，每个窗口算累积离均差的极差 R 和标准差 S，
    取 R/S 在各窗口的均值，再对 log(n) 回归 log(R/S) 的斜率就是 H。
    """
    r = returns[~np.isnan(returns)]
    n_obs = len(r)
    if n_obs < min_window * 4:
        return np.nan
    max_window = n_obs // 4
    window_sizes = np.unique(np.floor(np.logspace(np.log10(min_window), np.log10(max_window), num=16)).astype(int))
    window_sizes = window_sizes[window_sizes >= min_window]
    log_n, log_rs = [], []
    for n in window_sizes:
        n_blocks = n_obs // n
        if n_blocks < 1:
            continue
        rs_block = []
        for b in range(n_blocks):
            block = r[b * n : (b + 1) * n]
            dev = np.cumsum(block - block.mean())
            rng = dev.max() - dev.min()
            std = block.std(ddof=0)
            if std > 0:
                rs_block.append(rng / std)
        if rs_block:
            log_n.append(np.log(n))
            log_rs.append(np.log(np.mean(rs_block)))
    if len(log_n) < 4:
        return np.nan
    slope, _ = np.polyfit(log_n, log_rs, 1)
    return float(slope)


MIN_TRAIN_DAYS = 500  # 约 2 年交易日，训练期数据少于这个数就不分类，避免像 PLTR/UBER 那样
# 训练期内几乎没上市、本来该是"数据不足"却被默认归到某一类里污染结果


def classify_ticker(ticker: str, data_dir: str, train_start: str, train_end: str, block: int = 20) -> dict:
    px = pd.read_csv(Path(data_dir) / f"{ticker}_prices.csv", index_col=0, parse_dates=True).sort_index()
    window = px.loc[train_start:train_end, "adj_close"]
    log_ret = np.log(window).diff().to_numpy()
    n_days = int(np.sum(~np.isnan(log_ret)))
    ac = lag1_autocorr(log_ret, block=block) if n_days >= MIN_TRAIN_DAYS else np.nan
    h = hurst_rs(log_ret) if n_days >= MIN_TRAIN_DAYS else np.nan
    if np.isnan(ac):
        label = "数据不足，不分类"
    else:
        label = "均值回归(自相关)" if ac < 0 else "趋势延续(自相关)"
    return {
        "ticker": ticker,
        "训练期天数": n_days,
        f"{block}日区块自相关": ac,
        "Hurst指数": h,
        "分类(按区块自相关)": label,
        "Hurst支持均值回归": (np.nan if np.isnan(h) else bool(h < 0.5)),
    }


def build_oos_frame(ticker: str, mode: str, test_start: str, data_dir: str) -> pd.DataFrame:
    df = build_frame(ticker, mode, data_dir=data_dir)
    df = df[df["valid"]].copy()
    return df.loc[df.index >= test_start]


def main() -> None:
    ap = argparse.ArgumentParser(description="样本外检验：训练期算分类，测试期验证")
    ap.add_argument("--tickers", default=",".join(sorted(TICKER_CATEGORY)))
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="reports")
    ap.add_argument("--train-start", default="2011-01-01")
    ap.add_argument("--train-end", default="2018-12-31")
    ap.add_argument("--test-start", default="2019-01-01")
    args = ap.parse_args()

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]

    # 第一步：只用训练期（2011-2018）数据算分类，测试期数据完全不参与这一步
    cls_rows = [classify_ticker(t, args.data_dir, args.train_start, args.train_end) for t in tickers]
    cls_df = pd.DataFrame(cls_rows)
    cls_df["行业标签(手工,仅对照)"] = cls_df["ticker"].map(TICKER_CATEGORY).fillna("混合/其他")

    parts = [
        "# BBT 样本外检验：训练期（2011-2018）分类 vs 测试期（2019-2026）信号表现",
        "",
        f"- 训练期（算分类用）：{args.train_start} ~ {args.train_end}，测试期（验证用，训练时完全没看过）：{args.test_start} ~ 数据末尾",
        "- 分类方法：训练期收益率先按 20 个交易日（约一个月，和 BBT 月线布林带的窗口同一个尺度）"
        "聚合成不重叠区块收益，再算这些区块收益的 1 阶自相关——区块自相关<0 记'均值回归(自相关)'，"
        "否则记'趋势延续(自相关)'。**没有直接用日收益率的 1 阶自相关**：那个指标几乎所有流动性"
        "正常的股票都是弱负值（买卖价差造成的微观结构噪音，bid-ask bounce），和'这只股票在几周到"
        "几月尺度上是不是均值回归'是两件不同尺度的事，直接用会把 NVDA/TSLA 这类已知趋势股也分进"
        "均值回归一类，和已经观察到的行为矛盾。",
        "- Hurst 指数（R/S 法）作为第二个独立指标，H<0.5 支持均值回归、H>0.5 支持趋势延续，"
        "只用来交叉验证分类是否稳健，不直接参与分组——**这个指标本身噪音很大**，8 年日线数据算出来的"
        "Hurst 几乎都挤在 0.47~0.58 之间，离 0.5（随机游走）没差多少，不能单独当作可靠判据，"
        "这里只做参考，不是结论。",
        f"- 训练期交易日数 < {MIN_TRAIN_DAYS}（约 2 年）的标的记'数据不足，不分类'，不参与任何分组——"
        "避免像 PLTR/UBER 这种训练期内才刚上市、本来没法分类的标的被默认划进某一类，污染结果。",
        "- 这是为了避免手工按行业分类（bbt_backtest.py 的 TICKER_CATEGORY）可能存在的循环论证问题："
        "分类标准和被验证的信号表现用的是完全不重叠的两段时间。",
        "",
        "## 1. 每只标的的训练期分类结果",
        "",
        to_markdown(cls_df, float_fmt="{:.4f}"),
        "",
    ]

    ac_col = f"{20}日区块自相关"
    agree = cls_df[(cls_df["行业标签(手工,仅对照)"] != "混合/其他") & cls_df[ac_col].notna()].copy()
    agree["自相关与Hurst一致"] = (agree[ac_col] < 0) == agree["Hurst支持均值回归"]
    agree["区块自相关分类与行业标签一致"] = (
        (agree["分类(按区块自相关)"] == "均值回归(自相关)") & (agree["行业标签(手工,仅对照)"] == "防御/价值")
    ) | ((agree["分类(按区块自相关)"] == "趋势延续(自相关)") & (agree["行业标签(手工,仅对照)"] == "成长/动量"))
    n_classified = len(agree)
    n_excluded = int((cls_df["分类(按区块自相关)"] == "数据不足，不分类").sum())
    n_ac_hurst_agree = int(agree["自相关与Hurst一致"].sum())
    n_label_agree = int(agree["区块自相关分类与行业标签一致"].sum())
    parts += [
        "## 2. 和手工行业标签的一致性（仅供参考，不是本次检验的核心）",
        "",
        f"- 有 {n_excluded} 只标的因训练期数据不足被排除在外，不计入下面的一致性统计（{n_classified} 只参与）。",
        f"- 区块自相关 和 Hurst 两个独立指标，方向一致的标的数：{n_ac_hurst_agree} / {n_classified}"
        f"（两个指标都认为'均值回归'或都认为'趋势延续'）。",
        f"- 区块自相关分类 和 之前手工打的行业标签（防御/价值≈均值回归、成长/动量≈趋势延续）一致的标的数："
        f"{n_label_agree} / {n_classified}。如果这个数字偏低，说明行业标签不是均值回归特质的好代理，"
        "之前 5c 节看到的'防御股有效、成长股无效'可能部分是行业本身的其他因素（比如估值稳定性），"
        "不完全是'是否均值回归'这个机制在起作用。",
        "",
    ]

    modes = ["PE", "价格"]
    for mode in modes:
        frames = []
        for t in tickers:
            try:
                frames.append(build_oos_frame(t, mode, args.test_start, args.data_dir))
            except FileNotFoundError as exc:
                print(f"[{mode}] {t}: 缺少数据文件，已跳过（{exc.filename}）")
        if not frames:
            continue
        use = pd.concat(frames)
        label_map = cls_df.set_index("ticker")["分类(按区块自相关)"]
        use["分类(按区块自相关)"] = use["ticker"].map(label_map)

        base_mean = {h: use[f"r{h}"].dropna().mean() for h in HORIZONS}
        groups = {}
        for lab in ["均值回归(自相关)", "趋势延续(自相关)"]:
            groups[f"{lab}｜超买 score>=6"] = (use["score"] >= 6) & (use["分类(按区块自相关)"] == lab)
            groups[f"{lab}｜超卖 score<=-6"] = (use["score"] <= -6) & (use["分类(按区块自相关)"] == lab)
            groups[f"{lab}｜超买 score>=7"] = (use["score"] >= 7) & (use["分类(按区块自相关)"] == lab)
            groups[f"{lab}｜超卖 score<=-7"] = (use["score"] <= -7) & (use["分类(按区块自相关)"] == lab)
        table = _significance_rows(use, groups, HORIZONS, MIN_EVENTS)
        n_unclassified_days = int((use["分类(按区块自相关)"] == "数据不足，不分类").sum())

        parts += [
            f"## 3. 测试期（{args.test_start} 起）{mode} 版：按训练期分类拆分的两端尾部检验",
            "",
            f"测试期总有效天数：{len(use)}（其中 {n_unclassified_days} 天属于'数据不足，不分类'的标的，"
            f"不计入下面任何一组）；基准 60 日均值 {base_mean[60] * 100:.2f}%。"
            "分组标签是训练期（2011-2018）算出来的，测试期数据没有参与分类，这是真正的样本外检验。"
            "除了 score>=6/<=-6 之外额外加了 score>=7/<=-7 这个更收紧的阈值，用来检验'均值回归/趋势延续'"
            "这个分类假设在最极端档位上是否依然站得住，而不是只在 6 档位这个相对宽松的边界上成立。",
            "",
            to_markdown(table),
            "",
        ]

    report = "\n".join(parts)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "bbt_oos_classify.md"
    archive_before_overwrite(path)
    path.write_text(report, encoding="utf-8")
    print(f"报告已写入 {path}")


if __name__ == "__main__":
    main()
