"""BBT 核心：与 bbt.pine 逻辑一致的指标计算（不依赖网络）。

规则（与 Pine 版相同）：
  - 日、周、月各算一条 20 根、2 倍标准差的布林带（标准差取总体标准差，与 Pine 的 ta.stdev 一致）
  - 周/月由日线聚合：已结束周期的最后一个值（最近 n-1 个）+ 当前进行中的值，共 n 个
  - 收盘值高于上轨记 +1，低于下轨记 -1，轨内记 0
  - 状态保持：破上轨后保持 +1，直到收盘跌回中轨才清除；下轨对称
  - score = 日*1 + 周*2 + 月*4
"""
from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = [
    "rolling_bands",
    "agg_bands",
    "band_signal",
    "period_starts",
    "compute_bbt",
    "ttm_from_quarterly",
    "align_to_prices",
]


def rolling_bands(src: pd.Series, n: int, k: float):
    """日线布林带。窗口内有缺失值则结果为 NaN（与 Pine 的 ta.sma 行为一致）。"""
    basis = src.rolling(n).mean()
    dev = k * src.rolling(n).std(ddof=0)
    return basis, basis + dev, basis - dev


def agg_bands(src: pd.Series, new_period: np.ndarray, n: int, k: float):
    """由日线聚合出周/月布林带（对应 Pine 的 f_agg）。

    在每个周期开始的那一根，把上一根（上一周期最后一天）的值存入历史；
    历史最多保留 n-1 个，再加当前值，共 n 个，取均值和总体标准差。
    """
    vals = src.to_numpy(dtype=float)
    size = len(vals)
    basis = np.full(size, np.nan)
    up = np.full(size, np.nan)
    lo = np.full(size, np.nan)
    hist: list[float] = []
    for i in range(size):
        s = vals[i]
        if new_period[i] and i > 0 and not np.isnan(vals[i - 1]):
            hist.append(vals[i - 1])
            if len(hist) > n - 1:
                hist.pop(0)
        if not np.isnan(s) and len(hist) >= n - 1:
            window = np.array(hist[-(n - 1):] + [s])
            m = window.mean()
            d = k * window.std()  # 总体标准差
            basis[i] = m
            up[i] = m + d
            lo[i] = m - d
    return (
        pd.Series(basis, index=src.index),
        pd.Series(up, index=src.index),
        pd.Series(lo, index=src.index),
    )


def band_signal(cur: pd.Series, basis: pd.Series, up: pd.Series, lo: pd.Series, hold: bool = True):
    """信号 +1/0/-1 和 %B（对应 Pine 的 f_sig）。"""
    c = cur.to_numpy(dtype=float)
    b = basis.to_numpy(dtype=float)
    u = up.to_numpy(dtype=float)
    l = lo.to_numpy(dtype=float)
    size = len(c)
    sig = np.zeros(size, dtype=int)
    st = 0
    for i in range(size):
        if np.isnan(c[i]) or np.isnan(u[i]):
            st = 0
            raw = 0
        elif c[i] > u[i]:
            st = 1
            raw = 1
        elif c[i] < l[i]:
            st = -1
            raw = -1
        else:
            raw = 0
            if st == 1 and c[i] < b[i]:
                st = 0
            elif st == -1 and c[i] > b[i]:
                st = 0
        sig[i] = st if hold else raw
    with np.errstate(invalid="ignore", divide="ignore"):
        width = u - l
        pb = np.where(width > 0, (c - l) / width, np.nan)
    return pd.Series(sig, index=cur.index), pd.Series(pb, index=cur.index)


def period_starts(idx: pd.DatetimeIndex):
    """返回 (新周开始, 新月开始) 两个布尔数组（第一根不算）。"""
    iso = idx.isocalendar()
    wk = iso["year"].astype("int64").to_numpy() * 100 + iso["week"].astype("int64").to_numpy()
    mo = idx.year.to_numpy().astype("int64") * 100 + idx.month.to_numpy().astype("int64")

    def starts(key: np.ndarray) -> np.ndarray:
        out = np.zeros(len(key), dtype=bool)
        out[1:] = key[1:] != key[:-1]
        return out

    return starts(wk), starts(mo)


def compute_bbt(
    close: pd.Series,
    eps_ttm: pd.Series | None = None,
    mode: str = "PE",
    n: int = 20,
    k: float = 2.0,
    hold: bool = True,
) -> pd.DataFrame:
    """计算 BBT。

    close   : 日线收盘价（PE 模式请用未做分红调整的收盘价）
    eps_ttm : 与 close 同索引的 TTM EPS（PE 模式必需）
    mode    : "PE" 或 "价格"
    """
    if not isinstance(close.index, pd.DatetimeIndex):
        raise TypeError("close 的索引必须是 DatetimeIndex")
    if not close.index.is_monotonic_increasing:
        raise ValueError("close 的索引必须按时间升序")
    if n < 2:
        raise ValueError("n 必须 >= 2")

    close = close.astype(float)
    if mode == "PE":
        if eps_ttm is None:
            raise ValueError("PE 模式需要 eps_ttm")
        eps = eps_ttm.reindex(close.index)
        src = close / eps.where(eps > 0)  # EPS <= 0 时 PE 无效
    elif mode in ("价格", "PRICE", "price"):
        src = close.copy()
    else:
        raise ValueError(f"未知模式: {mode}")

    new_w, new_m = period_starts(close.index)

    bD, uD, lD = rolling_bands(src, n, k)
    sD, pbD = band_signal(src, bD, uD, lD, hold)
    bW, uW, lW = agg_bands(src, new_w, n, k)
    sW, pbW = band_signal(src, bW, uW, lW, hold)
    bM, uM, lM = agg_bands(src, new_m, n, k)
    sM, pbM = band_signal(src, bM, uM, lM, hold)

    out = pd.DataFrame(
        {
            "close": close,
            "src": src,
            "sD": sD,
            "sW": sW,
            "sM": sM,
            "pbD": pbD,
            "pbW": pbW,
            "pbM": pbM,
        }
    )
    out["score"] = out["sD"] * 1 + out["sW"] * 2 + out["sM"] * 4
    out["valid"] = uM.notna()  # 月线布林带可用，温度才完整
    return out


def ttm_from_quarterly(eps_q: pd.Series, lag_days: int = 1, max_gap_days: int = 140) -> pd.Series:
    """由"各季度每股收益（按财报发布日索引）"拼出 TTM EPS。

    - TTM = 最近 4 个季度之和
    - 相邻两次财报间隔超过 max_gap_days（说明缺了季度）的窗口记为 NaN
    - 财报发布后 lag_days 天才生效，避免用到当天收盘前还不知道的数据
    返回按"生效日"索引的 Series。
    """
    s = eps_q.dropna().astype(float).sort_index()
    idx = pd.to_datetime(s.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s = s[~s.index.duplicated(keep="last")]
    ttm = s.rolling(4).sum()
    gaps = s.index.to_series().diff().dt.days
    maxgap = gaps.rolling(3).max()
    ttm = ttm.where(maxgap <= max_gap_days)
    ttm.index = ttm.index + pd.Timedelta(days=lag_days)
    return ttm.dropna()


def align_to_prices(ttm: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """把阶梯状的 TTM EPS 向前填充到每个交易日。"""
    if ttm.empty:
        return pd.Series(np.nan, index=idx)
    union = ttm.index.union(idx)
    return ttm.reindex(union).ffill().reindex(idx)
