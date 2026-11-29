"""BBT 回测报告：按 score（以及三周期组合）分档，统计之后 5/20/60 个交易日的收益。

用法（先运行 bbt_fetch.py 缓存数据）：
    python bbt_backtest.py                       # 默认六只股票，PE 版和价格版都跑
    python bbt_backtest.py --tickers AAPL,KO --mode PE
    python bbt_backtest.py --no-hold             # 关闭"状态保持"

口径：信号用当天收盘值计算，收益从当天收盘到 h 个交易日后的收盘（分红复权价）。
这是"信号出现后的统计"，不是可交易的策略回测：没有交易成本，也假设能按当天收盘价成交。
"""
from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from bbt_core import align_to_prices, compute_bbt, ttm_from_quarterly

HORIZONS = (5, 20, 60)
MIN_SAMPLES = 30
DEFAULT_TICKERS = ["AAPL", "MSFT", "NVDA", "KO", "JPM", "GOOGL"]

# 分层抽样用：验证"均值回归信号只在防御/价值股上成立、成长/动量股上不成立"这个假设
# （KO vs NVDA 的对照），而不是随机抽全市场。不在字典里的 ticker 归为"混合/其他"。
TICKER_CATEGORY = {
    # 防御/价值：消费必需品 + 公用事业，历史上低 beta、更容易区间震荡
    "KO": "防御/价值", "PG": "防御/价值", "JNJ": "防御/价值", "PEP": "防御/价值",
    "CL": "防御/价值", "KMB": "防御/价值", "MO": "防御/价值", "PM": "防御/价值",
    "WMT": "防御/价值", "MCD": "防御/价值", "SO": "防御/价值", "DUK": "防御/价值",
    "NEE": "防御/价值", "D": "防御/价值", "XEL": "防御/价值", "CLX": "防御/价值",
    "KHC": "防御/价值", "GIS": "防御/价值", "HRL": "防御/价值",
    # 成长/动量：高成长科技/半导体，历史上高 beta、更容易趋势延续
    "NVDA": "成长/动量", "TSLA": "成长/动量", "AMD": "成长/动量", "META": "成长/动量",
    "AMZN": "成长/动量", "NFLX": "成长/动量", "CRM": "成长/动量", "SHOP": "成长/动量",
    "PLTR": "成长/动量", "AVGO": "成长/动量", "ANET": "成长/动量", "ADBE": "成长/动量",
    "NOW": "成长/动量", "UBER": "成长/动量", "MU": "成长/动量", "ASML": "成长/动量",
    "LRCX": "成长/动量", "SMCI": "成长/动量", "MRVL": "成长/动量",
}


def build_frame(
    ticker: str,
    mode: str,
    n: int = 20,
    k: float = 2.0,
    hold: bool = True,
    data_dir: str = "data",
    horizons=HORIZONS,
) -> pd.DataFrame:
    d = Path(data_dir)
    px = pd.read_csv(d / f"{ticker}_prices.csv", index_col=0, parse_dates=True).sort_index()
    eps_aligned = None
    if mode == "PE":
        eq = pd.read_csv(d / f"{ticker}_eps_q.csv", index_col=0, parse_dates=True)["eps"]
        ttm = ttm_from_quarterly(eq)
        eps_aligned = align_to_prices(ttm, px.index)
    res = compute_bbt(px["close"], eps_aligned, mode=mode, n=n, k=k, hold=hold)
    for h in horizons:
        res[f"r{h}"] = px["adj_close"].shift(-h) / px["adj_close"] - 1.0
    res["ticker"] = ticker
    return res


def classify(df: pd.DataFrame) -> pd.Series:
    pos = (df[["sD", "sW", "sM"]] > 0).any(axis=1)
    neg = (df[["sD", "sW", "sM"]] < 0).any(axis=1)
    cls = pd.Series("全无突破", index=df.index)
    cls[pos & ~neg] = "纯上破"
    cls[neg & ~pos] = "纯下破"
    cls[pos & neg] = "混合"
    return cls


def combo_label(df: pd.DataFrame) -> pd.Series:
    return (
        "月" + df["sM"].map("{:+d}".format)
        + " 周" + df["sW"].map("{:+d}".format)
        + " 日" + df["sD"].map("{:+d}".format)
    )


def summarize(
    df: pd.DataFrame, by: str | list[str], horizons=HORIZONS, min_samples: int = MIN_SAMPLES
) -> pd.DataFrame:
    by_cols = [by] if isinstance(by, str) else list(by)
    rows = []
    for key, g in df.groupby(by, sort=True):
        key_tuple = key if isinstance(key, tuple) else (key,)
        row = dict(zip(by_cols, key_tuple))
        row["天数"] = len(g)
        for h in horizons:
            r = g[f"r{h}"].dropna()
            row[f"{h}日均值%"] = r.mean() * 100 if len(r) else np.nan
            row[f"{h}日中位%"] = r.median() * 100 if len(r) else np.nan
            row[f"{h}日胜率%"] = (r > 0).mean() * 100 if len(r) else np.nan
        row["备注"] = "" if len(g) >= min_samples else f"样本<{min_samples}，仅供参考"
        rows.append(row)
    return pd.DataFrame(rows)


MIN_EVENTS = 10
N_BOOT = 2000
BOOT_SEED = 0


def episode_onsets(df: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """按 ticker 分组，把状态保持下连续为真的区间只留第一天（独立事件起点）。

    直接对"每日都为真"的样本取均值会把状态保持造成的重叠天数当成独立样本，
    虚增样本量。这里只取"上一天不满足、这一天满足"的那一天，去掉同一轮状态里
    后续重复出现的天数，更接近真正独立的事件数。
    """
    tagged = df.assign(_m=mask.to_numpy())
    out = []
    for _, g in tagged.groupby("ticker", sort=True):
        g = g.sort_index()
        m = g["_m"].to_numpy()
        prev = np.r_[False, m[:-1]]
        onset = m & ~prev
        out.append(g.loc[onset])
    cols = [c for c in df.columns]
    if not out:
        return df.iloc[0:0]
    return pd.concat(out)[cols]


def bootstrap_mean_ci(x: np.ndarray, n_boot: int = N_BOOT, seed: int = BOOT_SEED, alpha: float = 0.05):
    """对（已去重叠的）事件样本做有放回重抽样，返回 (均值, 95%下界, 95%上界)。"""
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    boots = x[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(x.mean()), float(lo), float(hi)


def _significance_rows(
    use: pd.DataFrame, groups: dict[str, pd.Series], horizons=HORIZONS, min_events: int = MIN_EVENTS
) -> pd.DataFrame:
    base_mean = {h: use[f"r{h}"].dropna().mean() for h in horizons}
    rows = []
    for label, mask in groups.items():
        onsets = episode_onsets(use, mask)
        row = {"分组": label, "独立事件数": len(onsets)}
        for h in horizons:
            x = onsets[f"r{h}"].dropna().to_numpy()
            mean, lo, hi = bootstrap_mean_ci(x)
            row[f"{h}日事件均值%"] = mean * 100 if len(x) else np.nan
            row[f"{h}日95%区间"] = f"[{lo * 100:.2f}, {hi * 100:.2f}]" if len(x) else ""
            row[f"{h}日全样本基准%"] = base_mean[h] * 100
            if len(x) == 0 or np.isnan(lo):
                row[f"{h}日是否显著"] = ""
            else:
                row[f"{h}日是否显著"] = "是" if (hi < base_mean[h] or lo > base_mean[h]) else "否"
        row["备注"] = "" if len(onsets) >= min_events else f"独立事件数<{min_events}，仅供参考"
        rows.append(row)
    return pd.DataFrame(rows)


def significance_section(use: pd.DataFrame, horizons=HORIZONS, min_events: int = MIN_EVENTS) -> list[str]:
    """逐个 score 档位的非重叠事件 + bootstrap 显著性检验（不只测两端尾部）。"""
    parts = [
        "## 5. 显著性检验：按 score 逐档（非重叠事件 + bootstrap）",
        "",
        "状态保持下同一个信号会连续出现很多天，直接对每日取均值会把独立样本数虚增很多倍。"
        "这里改成只取每次'进入该 score 档位的第一天'（上一天不是这个分数、这一天变成这个分数）作为"
        "一个独立事件，再对这些事件的 h 日收益做 bootstrap（有放回重抽样 "
        f"{N_BOOT} 次）得到 95% 区间，和全样本（所有有效日子）均值比较——"
        "区间不包含全样本均值，才算和基准有方向性差异。"
        "不只测 score>=6 / score<=-6 两端尾部，而是 -7 到 7 每个档位都测一遍，"
        "避免只看两端尾部而漏掉'中间档位看起来诱人、实际经不起检验'的情况"
        "（例如合并统计里 score=-4 这类裸均值很高的档位）。",
        "",
        "**注意 1（跨标的相关性）**：不同标的的事件仍可能落在同一段日历时间上（比如大盘普跌/普涨的那几天），"
        "这里没有处理这种跨标的相关性，区间会比真实情况偏窄，结果仍偏乐观，只能当作比"
        "'直接看每日均值'更保守的一个下限检验，不是严格的统计推断。",
        "",
        "**注意 2（多重比较）**：5a 节现在是 4 组 × 3 个窗口 = 12 次检验，5b 节对 15 个 score 档位 × 3 个窗口做了 45 次独立检验，"
        "没有做多重比较校正（如 Bonferroni）。在 95% 置信水平下，就算信号完全是噪声，"
        "纯粹靠随机也预期会出现约 2～3 个'是'。所以单看某一格'是否显著'是'是'没有意义，"
        "要看同一方向（比如超买端多个 score、多个窗口）是否同时显著且方向一致，"
        "孤立的一两个'是'更可能是多重比较下的假阳性。",
        "",
    ]
    tail_groups = {
        "极度超买 score>=6": use["score"] >= 6,
        "极度超卖 score<=-6": use["score"] <= -6,
        "极度超买 score>=7": use["score"] >= 7,
        "极度超卖 score<=-7": use["score"] <= -7,
    }
    parts += [
        "### 5a. 两端尾部汇总（score>=6/<=-6 和之前一致，便于对照；额外加 score>=7/<=-7 收紧阈值，"
        "检验更极端的超买超卖是否比 6 档位更显著、方向更一致，而不是信号在边缘档位被稀释）",
        "",
        to_markdown(_significance_rows(use, tail_groups, horizons, min_events)),
        "",
    ]

    score_groups = {f"score={int(s)}": use["score"] == s for s in sorted(use["score"].dropna().unique())}
    parts += [
        "### 5b. 每个 score 档位单独检验",
        "",
        to_markdown(_significance_rows(use, score_groups, horizons, min_events)),
        "",
    ]

    if "类型" in use.columns:
        cat_tail_groups = {}
        for cat in ["防御/价值", "成长/动量"]:
            cat_tail_groups[f"{cat}｜超买 score>=6"] = (use["score"] >= 6) & (use["类型"] == cat)
            cat_tail_groups[f"{cat}｜超卖 score<=-6"] = (use["score"] <= -6) & (use["类型"] == cat)
            cat_tail_groups[f"{cat}｜超买 score>=7"] = (use["score"] >= 7) & (use["类型"] == cat)
            cat_tail_groups[f"{cat}｜超卖 score<=-7"] = (use["score"] <= -7) & (use["类型"] == cat)
        parts += [
            "### 5c. 按类型（防御/价值 vs 成长/动量）拆分的两端尾部检验",
            "",
            "用分层抽样后的约 19+19 只标的重新做一遍 5a 的检验，但先按类型分组，"
            "检验'均值回归信号只在防御/价值股上显著、成长/动量股上不显著'这个假设能不能在"
            "更大样本下站住，而不是靠 KO/NVDA 各一只股票的偶然性。",
            "",
            to_markdown(_significance_rows(use, cat_tail_groups, horizons, min_events)),
            "",
        ]
    return parts


def to_markdown(df: pd.DataFrame, float_fmt: str = "{:.2f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else float_fmt.format(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def make_report(frames: dict[str, pd.DataFrame], mode: str, title_note: str = "", horizons=HORIZONS) -> str:
    allf = pd.concat(frames.values())
    use = allf[allf["valid"]].copy()
    use["类别"] = classify(use)
    use["组合"] = combo_label(use)
    use["年代"] = np.where(use.index.year <= 2019, "≤2019", "≥2020")
    use["类型"] = use["ticker"].map(TICKER_CATEGORY).fillna("混合/其他")

    parts = [f"# BBT 回测报告（{mode} 版）", ""]
    if title_note:
        parts += [title_note, ""]
    parts += [
        f"- 标的：{', '.join(frames.keys())}",
        f"- 样本区间：{use.index.min().date()} ～ {use.index.max().date()}（只统计月线布林带已可用的日子）",
        f"- 总天数：{len(use)}",
        "- 收益口径：当天收盘到 h 个交易日后收盘，分红复权；无交易成本。",
        "- **重要**：相邻交易日的观测高度重叠、互相不独立（状态保持下同一个信号会连续出现很多天），"
        "样本数看起来大，但有效独立样本远少于天数，别把均值差异当作显著。",
        "",
    ]

    base = {"天数": len(use)}
    for h in horizons:
        r = use[f"r{h}"].dropna()
        base[f"{h}日均值%"] = r.mean() * 100
        base[f"{h}日中位%"] = r.median() * 100
        base[f"{h}日胜率%"] = (r > 0).mean() * 100
    parts += ["## 0. 基准（所有有效日子）", "", to_markdown(pd.DataFrame([{"组": "全部", **base}])), ""]

    parts += ["## 1. 按 score 分档", "", to_markdown(summarize(use, "score", horizons)), ""]
    parts += [
        "## 1b. 按标的拆开的 score 分档",
        "",
        "检验'分数越负、收益越高'这条均值回归曲线是否在每只标的上都存在，还是被某一只"
        "（例如高波动的 NVDA）单独拉出来的。拆到单只标的后格子样本量会明显变小，"
        "标了'仅供参考'的格子不要当作稳定结论。",
        "",
        to_markdown(summarize(use, ["ticker", "score"], horizons)),
        "",
    ]
    parts += [
        "## 1c. 按类型（防御/价值 vs 成长/动量）拆开的 score 分档",
        "",
        "分层抽样检验：不随机抽全市场，而是按已经观察到的 KO（防御/价值）vs NVDA（成长/动量）"
        "这个对照，各扩到约 19 只同类型标的，直接检验'均值回归信号只在防御/价值股成立、"
        "成长/动量股不成立'这个假设是否能在更大样本下复现，而不是被单只股票的偶然走势带偏。"
        "不在这两类字典里的标的（AAPL/MSFT/JPM/GOOGL 等）归为'混合/其他'，不参与这个对照。",
        "",
        to_markdown(summarize(use, ["类型", "score"], horizons)),
        "",
    ]
    parts += [
        "## 2. 按类别：纯上破 / 纯下破 / 混合 / 全无突破",
        "",
        "这一节检验 1/2/4 编码里'混合'状态（score 会撞值）是否和同分数的纯状态表现不同。",
        "",
        to_markdown(summarize(use, "类别", horizons)),
        "",
    ]
    parts += [
        "## 2b. 按标的拆开的类别",
        "",
        "检验第 2 节里'纯下破优于纯上破'这个差异是不是被各股纯上破/纯下破天数占比不均衡"
        "（例如成长股大部分时间都在纯上破状态，防御股下破天数占比更高）所混淆——"
        "如果均值回归是真信号，同一只股票内部'纯下破'也应该系统性优于'纯上破'；"
        "如果只在合并样本里出现、拆开后某几只股票反而是纯上破更高，说明第 2 节的差异更可能是成分效应。",
        "",
        to_markdown(summarize(use, ["ticker", "类别"], horizons)),
        "",
    ]
    parts += [
        "## 3. 按三周期组合（比 score 更细，没有撞值）",
        "",
        to_markdown(summarize(use, "组合", horizons)),
        "",
    ]
    parts += [
        "## 3b. 按年代拆开的 score 分档（≤2019 vs ≥2020）",
        "",
        "检验均值回归效应是不是只在某一段宏观环境（比如疫情前的低利率时期）成立，"
        "换了环境就消失。切分点取 2019/2020 年之交；拆开后格子样本量会明显变小，"
        "标了'仅供参考'的格子不要当作稳定结论。",
        "",
        to_markdown(summarize(use, ["年代", "score"], horizons)),
        "",
    ]

    cnt = (
        use.groupby(["ticker", "类别"]).size().unstack(fill_value=0).reset_index()
    )
    parts += ["## 4. 各标的各类别天数", "", to_markdown(cnt, "{:.0f}"), ""]
    parts += significance_section(use, horizons)
    return "\n".join(parts)


def archive_before_overwrite(path: Path) -> None:
    """每次要覆盖一份报告前，先把旧版本存一份快照到 reports/archive/。

    这份报告里的每一节都是一次具体的分析决定（用哪些标的、测哪个假设），版本之间
    不是简单的"更新"关系——比如从 6 只标的扩到 42 只分层抽样后，旧版本回答的是不同的
    问题，直接覆盖会把这些问题各自的证据链弄丢。用旧文件自己的 mtime 命名快照，
    保留的是"这份报告在被替换前已经存在了多久"这个事实，而不是本次运行的时间。
    """
    if not path.exists():
        return
    archive_dir = path.parent / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y%m%d_%H%M")
    dest = archive_dir / f"{path.stem}__until_{stamp}{path.suffix}"
    if not dest.exists():  # 同一分钟内重复跑不覆盖已经存的快照
        shutil.copy2(path, dest)
        print(f"[archive] {path.name} 的旧版本已存档 -> {dest}")


def main() -> None:
    ap = argparse.ArgumentParser(description="BBT 回测报告")
    ap.add_argument("--tickers", default=",".join(DEFAULT_TICKERS))
    ap.add_argument("--mode", choices=["PE", "价格", "both"], default="both")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="reports")
    ap.add_argument("--len", type=int, default=20, dest="n")
    ap.add_argument("--mult", type=float, default=2.0)
    ap.add_argument("--no-hold", action="store_true")
    args = ap.parse_args()

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    modes = ["PE", "价格"] if args.mode == "both" else [args.mode]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    for mode in modes:
        frames = {}
        for t in tickers:
            try:
                frames[t] = build_frame(t, mode, args.n, args.mult, not args.no_hold, args.data_dir)
            except FileNotFoundError as exc:
                print(f"[{mode}] {t}: 缺少数据文件，已跳过（{exc.filename}）")
        if not frames:
            print(f"[{mode}] 没有可用数据，请先运行 bbt_fetch.py")
            continue
        report = make_report(frames, mode)
        path = out / f"bbt_report_{mode}.md"
        archive_before_overwrite(path)
        path.write_text(report, encoding="utf-8")
        pd.concat(frames.values()).to_csv(out / f"bbt_daily_{mode}.csv")
        print(f"[{mode}] 报告已写入 {path}")


if __name__ == "__main__":
    main()
