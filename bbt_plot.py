"""快速看图：价格 + 温度柱状线 + 当前状态的嵌套方块（左下角重合，边长比 月:周:日 = 4:2:1）。

用法：
    python bbt_plot.py AAPL --mode PE --days 750
    python bbt_plot.py AAPL --mode 价格 --out charts/AAPL_price.png

绿 = 上破，红 = 下破，白 = 无突破。图中文字用英文（M/W/D），避免没有中文字体时显示成方框。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from bbt_backtest import build_frame  # noqa: E402

UP = "#2e9e5b"
DN = "#d64545"
NEUTRAL = "#9a9a9a"


def _fill(sig: int) -> str:
    return UP if sig > 0 else DN if sig < 0 else "white"


def plot_bbt(df: pd.DataFrame, title: str, path: str | Path, last_n: int = 750) -> None:
    d = df.iloc[-last_n:]
    fig = plt.figure(figsize=(12, 7))
    gs = fig.add_gridspec(2, 2, width_ratios=[5, 1.2], height_ratios=[2, 1], wspace=0.04, hspace=0.12)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[1, 0], sharex=ax1)
    axg = fig.add_subplot(gs[1, 1])
    axi = fig.add_subplot(gs[0, 1])
    axi.axis("off")

    ax1.plot(d.index, d["close"], lw=1.2, color="#333333")
    ax1.set_title(title)
    ax1.set_ylabel("Close")
    ax1.grid(alpha=0.25)
    plt.setp(ax1.get_xticklabels(), visible=False)

    colors = np.where(d["score"] > 0, UP, np.where(d["score"] < 0, DN, NEUTRAL))
    ax2.bar(d.index, d["score"], color=colors, width=1.0)
    for y, ls in ((0, "-"), (7, "--"), (-7, "--")):
        ax2.axhline(y, color="#888888", lw=0.8, ls=ls)
    ax2.set_ylim(-8, 8)
    ax2.set_ylabel("Temperature")
    ax2.grid(alpha=0.25)

    last = df.iloc[-1]
    sM, sW, sD = int(last["sM"]), int(last["sW"]), int(last["sD"])
    for size, sig in ((4, sM), (2, sW), (1, sD)):  # 先画大的，后画小的
        axg.add_patch(Rectangle((0, 0), size, size, facecolor=_fill(sig), edgecolor="black", lw=1.2))
    axg.set_xlim(-0.6, 6.2)
    axg.set_ylim(-0.6, 4.6)
    axg.set_aspect("equal")
    axg.axis("off")
    axg.text(4.15, 3.6, f"M x4  {sM * 4:+d}", va="center", fontsize=9)
    axg.text(2.15, 1.6, f"W x2  {sW * 2:+d}", va="center", fontsize=9)
    axg.text(1.15, 0.5, f"D x1  {sD:+d}", va="center", fontsize=9)

    score = int(last["score"])
    axi.text(0.0, 0.8, f"{d.index[-1].date()}", fontsize=11, transform=axi.transAxes)
    axi.text(0.0, 0.6, f"Temperature: {score:+d}", fontsize=13, weight="bold", transform=axi.transAxes)
    pbm = last["pbM"]
    axi.text(0.0, 0.42, f"%B  D {last['pbD']:.2f}\n     W {last['pbW']:.2f}\n     M {pbm:.2f}", fontsize=9, transform=axi.transAxes)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description="BBT 快速看图")
    ap.add_argument("ticker")
    ap.add_argument("--mode", choices=["PE", "价格"], default="PE")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--days", type=int, default=750)
    ap.add_argument("--no-hold", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    t = args.ticker.upper()
    df = build_frame(t, args.mode, hold=not args.no_hold, data_dir=args.data_dir)
    df = df[df["valid"]]
    out = args.out or f"charts/{t}_{'PE' if args.mode == 'PE' else 'price'}.png"
    plot_bbt(df, f"{t}  BBT ({'PE' if args.mode == 'PE' else 'Price'})", out, args.days)
    print(f"已保存 {out}")


if __name__ == "__main__":
    main()
