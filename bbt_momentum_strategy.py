"""系统性"买强势、持有到转弱"策略回测：不是测"信号出现后 h 天的平均收益"，
是测真实的交易——score 进入 >=6（强势/超买保持状态）那天的收盘价买入，score 跌破 6
那天的收盘价卖出，把每只标的这样的"持仓段"串起来，和这只标的本身的买入持有收益比。

动机：前面几轮发现"成长/动量股超买后收益不降反升"（动量延续），用户由此提出一个投资思路——
找成长股、买入持有 10-20 年不动。但那几轮测试的 42 只标的是手工挑的、而且是已经知道在
2011-2026 这段赢了的标的，存在幸存者偏差。这里加一组"非精选对照"：选一批有名但后来停滞/
下跌过的大盘股（INTC/GE/IBM/DIS/BA/NKE/SBUX/F/GM/T/VZ/PFE/PYPL/ROKU），不是因为它们赢了
才选进来，是因为它们历史够长、知名度够高、且确实经历过"强势期"，用来检验"买强势、持有到
转弱"这条规则是不是普遍有效，还是只在事后看对的那几只标的上有效。

用法（先跑过 bbt_fetch.py 缓存数据）：
    python bbt_momentum_strategy.py
    python bbt_momentum_strategy.py --tickers NVDA,KO,INTC --mode 价格
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from bbt_backtest import TICKER_CATEGORY, archive_before_overwrite, build_frame, to_markdown

CONTROL_TICKERS = [
    "INTC", "GE", "IBM", "DIS", "BA", "NKE", "SBUX", "F", "GM", "T", "VZ", "PFE", "PYPL", "ROKU",
]
TRADING_DAYS_PER_YEAR = 252


def score_episodes(df: pd.DataFrame, threshold: int = 6) -> pd.DataFrame:
    """找出 score>=threshold（或 <=-threshold，threshold 为负时）连续成立的区间。

    入场：区间第一天（上一天不满足）的收盘价；出场：区间结束后第一天（score 不再满足）的
    收盘价——这天才观察到状态转弱，用这天收盘价卖出，不是未来函数。如果区间一直延续到数据
    末尾还没结束，标记为 open（没有出场价，不计入已实现收益统计，这是标准做法：未平仓不能
    算进已实现收益里）。
    """
    d = df.sort_index()
    if threshold >= 0:
        mask = (d["score"] >= threshold).to_numpy()
    else:
        mask = (d["score"] <= threshold).to_numpy()
    idx = d.index
    px = d["adj_close"].to_numpy() if "adj_close" in d.columns else d["close"].to_numpy()
    n = len(d)
    rows = []
    i = 0
    while i < n:
        if not mask[i]:
            i += 1
            continue
        start = i
        while i < n and mask[i]:
            i += 1
        end = i  # 第一个不满足的下标，或者 n（数据末尾，没有出场）
        is_open = end >= n
        entry_date, entry_px = idx[start], px[start]
        if is_open:
            exit_date, exit_px, hold_days, ret = None, None, n - 1 - start, np.nan
        else:
            exit_date, exit_px = idx[end], px[end]
            hold_days = end - start
            ret = exit_px / entry_px - 1.0
        rows.append(
            {
                "entry_date": entry_date,
                "exit_date": exit_date,
                "持仓交易日": hold_days,
                "收益": ret,
                "未平仓": is_open,
            }
        )
    cols = ["entry_date", "exit_date", "持仓交易日", "收益", "未平仓"]
    return pd.DataFrame(rows, columns=cols)


def reversion_trades(
    df: pd.DataFrame, buy_threshold: int = -6, sell_threshold: int = 6, allow_short: bool = False
) -> pd.DataFrame:
    """经典布林带"低买高卖"：score 跌到 buy_threshold（默认 -6，超卖）买入，
    一直持有到 score 涨到 sell_threshold（默认 +6，超买）才卖出——不是像 score_episodes()
    那样只吃"极端状态保持"那一小段，是吃从超卖恢复到超买之间的整段行情。

    allow_short=True 时，卖出多头的同一天立刻反手做空（美股有做空机制，用户要求测一下），
    空头持有到 score 再跌回 buy_threshold 才平仓反手做多，这样策略全程都在场内，没有空仓。
    allow_short=False 时卖出后空仓等待下一次 score 跌到 buy_threshold 才再次买入。
    不建模融券成本、保证金、无法借到券等做空特有的摩擦——和项目里"不计交易成本"是同一个
    简化假设，结果如果本来就不好，加上这些摩擦只会更差，不会把结论反过来。
    """
    d = df.sort_index()
    scores = d["score"].to_numpy()
    idx = d.index
    px = d["adj_close"].to_numpy() if "adj_close" in d.columns else d["close"].to_numpy()
    n = len(d)
    rows = []
    position = None  # None / "多" / "空"
    entry_i = None
    for i in range(n):
        s = scores[i]
        if position is None:
            if s <= buy_threshold:
                position, entry_i = "多", i
            elif allow_short and s >= sell_threshold:
                position, entry_i = "空", i
        elif position == "多":
            if s >= sell_threshold:
                ret = px[i] / px[entry_i] - 1.0
                rows.append(
                    {"方向": "多", "entry_date": idx[entry_i], "exit_date": idx[i],
                     "持仓交易日": i - entry_i, "收益": ret, "未平仓": False}
                )
                position, entry_i = ("空", i) if allow_short else (None, None)
        elif position == "空":
            if s <= buy_threshold:
                ret = px[entry_i] / px[i] - 1.0  # 做空：价格跌才赚钱
                rows.append(
                    {"方向": "空", "entry_date": idx[entry_i], "exit_date": idx[i],
                     "持仓交易日": i - entry_i, "收益": ret, "未平仓": False}
                )
                position, entry_i = "多", i
    if position is not None:
        rows.append(
            {"方向": position, "entry_date": idx[entry_i], "exit_date": None,
             "持仓交易日": n - 1 - entry_i, "收益": np.nan, "未平仓": True}
        )
    cols = ["方向", "entry_date", "exit_date", "持仓交易日", "收益", "未平仓"]
    return pd.DataFrame(rows, columns=cols)


def _strategy_cagr(trades: pd.DataFrame, total_days: int, years: float) -> dict:
    closed = trades[~trades["未平仓"]]
    growth = float(np.prod(1.0 + closed["收益"].to_numpy())) if not closed.empty else 1.0
    exposure_days = int(trades["持仓交易日"].sum())
    cagr = growth ** (1 / years) - 1 if years > 0 and growth > 0 else np.nan
    return {
        "段数(已平仓)": len(closed),
        "段数(未平仓)": int(trades["未平仓"].sum()),
        "持仓天数占比%": exposure_days / total_days * 100 if total_days else np.nan,
        "CAGR%": cagr * 100 if not np.isnan(cagr) else np.nan,
    }


def reversion_summary(ticker: str, mode: str, data_dir: str, buy_threshold: int = -6, sell_threshold: int = 6) -> dict | None:
    df = build_frame(ticker, mode, data_dir=data_dir)
    px = pd.read_csv(Path(data_dir) / f"{ticker}_prices.csv", index_col=0, parse_dates=True).sort_index()
    df = df.join(px[["adj_close"]])
    valid = df[df["valid"]].copy()
    if valid.empty:
        return None

    total_days = len(valid)
    years = total_days / TRADING_DAYS_PER_YEAR
    bh_cagr = (valid["adj_close"].iloc[-1] / valid["adj_close"].iloc[0]) ** (1 / years) - 1 if years > 0 else np.nan

    long_only = reversion_trades(valid, buy_threshold, sell_threshold, allow_short=False)
    long_short = reversion_trades(valid, buy_threshold, sell_threshold, allow_short=True)
    lo = _strategy_cagr(long_only, total_days, years)
    ls = _strategy_cagr(long_short, total_days, years)

    row = {
        "ticker": ticker,
        "类型": TICKER_CATEGORY.get(ticker, "非精选对照" if ticker in CONTROL_TICKERS else "混合/其他"),
        "全样本天数": total_days,
        "买入持有CAGR%": bh_cagr * 100 if not np.isnan(bh_cagr) else np.nan,
    }
    for k, v in lo.items():
        row[f"多头{k}"] = v
    for k, v in ls.items():
        row[f"多空{k}"] = v
    row["多头跑赢买入持有"] = (
        np.nan if np.isnan(row["买入持有CAGR%"]) or np.isnan(row["多头CAGR%"]) else bool(row["多头CAGR%"] > row["买入持有CAGR%"])
    )
    row["多空跑赢买入持有"] = (
        np.nan if np.isnan(row["买入持有CAGR%"]) or np.isnan(row["多空CAGR%"]) else bool(row["多空CAGR%"] > row["买入持有CAGR%"])
    )
    return row


def ticker_summary(ticker: str, mode: str, data_dir: str, threshold: int = 6) -> dict:
    df = build_frame(ticker, mode, data_dir=data_dir)
    px = pd.read_csv(Path(data_dir) / f"{ticker}_prices.csv", index_col=0, parse_dates=True).sort_index()
    df = df.join(px[["adj_close"]])  # build_frame() 本身不带 adj_close，这里补上（算收益要用分红复权价）
    valid = df[df["valid"]].copy()
    if valid.empty:
        return None
    episodes = score_episodes(valid, threshold)
    closed = episodes[~episodes["未平仓"]].copy()

    total_days = len(valid)
    start_px = valid["adj_close"].iloc[0]
    end_px = valid["adj_close"].iloc[-1]
    years = total_days / TRADING_DAYS_PER_YEAR
    bh_cagr = (end_px / start_px) ** (1 / years) - 1 if years > 0 else np.nan

    if closed.empty:
        strat_growth = 1.0
        exposure_days = 0
    else:
        strat_growth = float(np.prod(1.0 + closed["收益"].to_numpy()))
        exposure_days = int(closed["持仓交易日"].sum())
    strat_cagr = strat_growth ** (1 / years) - 1 if years > 0 and strat_growth > 0 else np.nan
    exposure_pct = exposure_days / total_days * 100 if total_days else np.nan

    return {
        "ticker": ticker,
        "类型": TICKER_CATEGORY.get(ticker, "非精选对照" if ticker in CONTROL_TICKERS else "混合/其他"),
        "全样本天数": total_days,
        "买入持有CAGR%": bh_cagr * 100 if not np.isnan(bh_cagr) else np.nan,
        "策略段数(已平仓)": len(closed),
        "策略段数(未平仓)": int(episodes["未平仓"].sum()),
        "策略持仓天数占比%": exposure_pct,
        "策略CAGR%(只算已平仓段的复利)": strat_cagr * 100 if not np.isnan(strat_cagr) else np.nan,
        "策略跑赢买入持有": (
            np.nan if np.isnan(bh_cagr) or np.isnan(strat_cagr) else bool(strat_cagr > bh_cagr)
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="买强势、持有到转弱 策略回测")
    default_tickers = sorted(set(TICKER_CATEGORY) | set(CONTROL_TICKERS) | {"AAPL", "MSFT", "JPM", "GOOGL"})
    ap.add_argument("--tickers", default=",".join(default_tickers))
    ap.add_argument("--mode", choices=["PE", "价格", "both"], default="both")
    ap.add_argument("--threshold", type=int, default=6)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="reports")
    args = ap.parse_args()

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    modes = ["PE", "价格"] if args.mode == "both" else [args.mode]

    parts = [
        "# BBT 策略回测：买入强势状态（score>=6），持有到转弱再卖出",
        "",
        "测的不是'信号出现后 h 天的平均收益'，是真实交易：score 进入 >=6 那天收盘价买入，"
        "score 跌破 6 那天收盘价卖出，把同一只标的的所有这种持仓段串起来复利，"
        "和这只标的本身整个样本期的买入持有 CAGR 比。未平仓的段（一直强势到数据末尾）"
        "不计入已实现收益统计。",
        "",
        "标的分四组：**成长/动量**、**防御/价值**（和之前几轮一样，`bbt_backtest.TICKER_CATEGORY`）、"
        "**非精选对照**（INTC/GE/IBM/DIS/BA/NKE/SBUX/F/GM/T/VZ/PFE/PYPL/ROKU——"
        "选这些不是因为知道它们赢了，是因为它们历史够长、曾经有过强势期，用来检验这条规则是不是"
        "只在事后看对的那几只标的上有效）、**混合/其他**（AAPL/MSFT/JPM/GOOGL）。",
        "",
    ]

    for mode in modes:
        rows = [r for t in tickers if (r := ticker_summary(t, mode, args.data_dir, args.threshold)) is not None]
        df = pd.DataFrame(rows)
        parts += [f"## {mode} 版：逐标的明细", "", to_markdown(df.sort_values(["类型", "ticker"])), ""]

        agg = (
            df.groupby("类型")
            .agg(
                标的数=("ticker", "count"),
                平均买入持有CAGR=("买入持有CAGR%", "mean"),
                平均策略CAGR=("策略CAGR%(只算已平仓段的复利)", "mean"),
                平均持仓天数占比=("策略持仓天数占比%", "mean"),
                策略跑赢买入持有的标的数=("策略跑赢买入持有", "sum"),
            )
            .reset_index()
        )
        agg["策略跑赢买入持有占比%"] = agg["策略跑赢买入持有的标的数"] / agg["标的数"] * 100
        parts += [f"## {mode} 版：按类型汇总", "", to_markdown(agg), ""]

    parts += [
        "# BBT 策略回测 2：经典低买高卖（score<=-6 买入，score>=6 卖出）",
        "",
        "用户指出上面测的方向反了：布林带指标最基本的用法应该是超卖买、超买卖，不是追着强势买。"
        "这里改测：score 跌到 -6 买入，一直持有到涨回 +6 才卖出——吃的是从超卖恢复到超买之间的"
        "整段行情，不是只吃'极端状态保持'那一小段。另外测了一个多空轮动版本：卖出多头后立刻反手"
        "做空（score<=-6 时平空转多），全程在场内，没有空仓；不建模融券成本/保证金/无法借券，"
        "和项目里'不计交易成本'是同一个简化假设。",
        "",
    ]
    for mode in modes:
        rows = [r for t in tickers if (r := reversion_summary(t, mode, args.data_dir)) is not None]
        df = pd.DataFrame(rows)
        parts += [f"## {mode} 版：逐标的明细", "", to_markdown(df.sort_values(["类型", "ticker"])), ""]

        agg = (
            df.groupby("类型")
            .agg(
                标的数=("ticker", "count"),
                平均买入持有CAGR=("买入持有CAGR%", "mean"),
                平均多头CAGR=("多头CAGR%", "mean"),
                平均多头持仓占比=("多头持仓天数占比%", "mean"),
                多头跑赢买入持有数=("多头跑赢买入持有", "sum"),
                平均多空CAGR=("多空CAGR%", "mean"),
                平均多空持仓占比=("多空持仓天数占比%", "mean"),
                多空跑赢买入持有数=("多空跑赢买入持有", "sum"),
            )
            .reset_index()
        )
        agg["多头跑赢占比%"] = agg["多头跑赢买入持有数"] / agg["标的数"] * 100
        agg["多空跑赢占比%"] = agg["多空跑赢买入持有数"] / agg["标的数"] * 100
        parts += [f"## {mode} 版：按类型汇总", "", to_markdown(agg), ""]

    report = "\n".join(parts)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "bbt_momentum_strategy.md"
    archive_before_overwrite(path)
    path.write_text(report, encoding="utf-8")
    print(f"报告已写入 {path}")


if __name__ == "__main__":
    main()
