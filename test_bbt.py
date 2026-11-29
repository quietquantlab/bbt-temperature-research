"""自测：python test_bbt.py   （也可以用 pytest）"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bbt_core import (
    agg_bands,
    align_to_prices,
    band_signal,
    compute_bbt,
    period_starts,
    rolling_bands,
    ttm_from_quarterly,
)


def _prices(n_days: int = 900, seed: int = 1) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=n_days)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n_days))), index=idx)


def test_daily_bands_match_manual():
    s = _prices(60)
    basis, up, lo = rolling_bands(s, 20, 2.0)
    w = s.iloc[40:60].to_numpy()
    assert abs(basis.iloc[59] - w.mean()) < 1e-9
    assert abs(up.iloc[59] - (w.mean() + 2 * w.std())) < 1e-9  # 总体标准差
    assert np.isnan(basis.iloc[18])


def test_agg_bands_match_independent_resample():
    """用 pandas 的 groupby 独立算一遍周线窗口，和循环实现对比。"""
    s = _prices(400)
    new_w, _ = period_starts(s.index)
    basis, up, lo = agg_bands(s, new_w, 20, 2.0)

    iso = s.index.isocalendar()
    key = iso["year"].astype(int) * 100 + iso["week"].astype(int)
    last_of_week = s.groupby(key.to_numpy()).last()
    keys_in_order = list(dict.fromkeys(key.to_numpy()))

    checked = 0
    for i in range(len(s)):
        cur_key = key.iloc[i]
        pos = keys_in_order.index(cur_key)
        if pos < 19:
            assert np.isnan(basis.iloc[i])
            continue
        prev_keys = keys_in_order[pos - 19:pos]
        window = np.array([last_of_week[k] for k in prev_keys] + [s.iloc[i]])
        assert abs(basis.iloc[i] - window.mean()) < 1e-9
        assert abs(up.iloc[i] - (window.mean() + 2 * window.std())) < 1e-9
        checked += 1
    assert checked > 100


def test_hold_state_machine():
    idx = pd.bdate_range("2024-01-01", periods=6)
    cur = pd.Series([11.0, 10.5, 9.9, 10.0, 7.0, 10.1], index=idx)
    basis = pd.Series(10.0, index=idx)
    up = pd.Series(11.0 - 0.5, index=idx)  # 上轨 10.5
    lo = pd.Series(8.0, index=idx)
    sig, _ = band_signal(cur, basis, up, lo, hold=True)
    # 11>10.5 上破；10.5 不高于上轨但仍>中轨，保持；9.9<中轨，清除；10.0 轨内；7<8 下破；10.1>中轨，清除
    assert list(sig) == [1, 1, 0, 0, -1, 0]
    raw, _ = band_signal(cur, basis, up, lo, hold=False)
    assert list(raw) == [1, 0, 0, 0, -1, 0]


def test_score_range_and_collision():
    df = compute_bbt(_prices(1200), mode="价格")
    assert df["score"].between(-7, 7).all()
    # 枚举全部 27 种（日,周,月）组合：score 只有 15 个不同取值，说明存在撞值
    from itertools import product

    by_score: dict[int, list[tuple[int, int, int]]] = {}
    for d, w, m in product((-1, 0, 1), repeat=3):
        by_score.setdefault(d * 1 + w * 2 + m * 4, []).append((d, w, m))
    assert len(by_score) == 15
    # +1 对应"仅日线上破"和"月上破+周下破+日下破"等多种组合
    assert (1, 0, 0) in by_score[1] and (-1, -1, 1) in by_score[1]
    # 极端值唯一
    assert by_score[7] == [(1, 1, 1)] and by_score[-7] == [(-1, -1, -1)]


def test_no_lookahead():
    """截断到某一天重算，该天的信号必须与完整序列里一致（没有用到未来数据）。"""
    s = _prices(900)
    full = compute_bbt(s, mode="价格")
    for cut in (500, 640, 777):
        part = compute_bbt(s.iloc[: cut + 1], mode="价格")
        a = full.iloc[cut][["sD", "sW", "sM", "score"]].to_numpy()
        b = part.iloc[-1][["sD", "sW", "sM", "score"]].to_numpy()
        assert (a == b).all(), (cut, a, b)


def test_pe_invalid_when_eps_nonpositive():
    s = _prices(100)
    eps = pd.Series(5.0, index=s.index)
    eps.iloc[30:40] = -1.0
    eps.iloc[50] = 0.0
    df = compute_bbt(s, eps, mode="PE")
    assert df["src"].iloc[30:40].isna().all()
    assert np.isnan(df["src"].iloc[50])
    assert abs(df["src"].iloc[10] - s.iloc[10] / 5.0) < 1e-9


def test_ttm_and_alignment():
    dates = pd.to_datetime(["2023-01-30", "2023-04-28", "2023-07-28", "2023-10-27", "2024-01-30"])
    eps_q = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=dates)
    ttm = ttm_from_quarterly(eps_q, lag_days=1)
    assert list(ttm.values) == [10.0, 14.0]  # 1+2+3+4, 2+3+4+5
    assert ttm.index[0] == pd.Timestamp("2023-10-28")  # 财报日 + 1 天才生效

    idx = pd.bdate_range("2023-10-20", "2024-02-10")
    al = align_to_prices(ttm, idx)
    assert np.isnan(al.loc["2023-10-27"])  # 财报发布当天还不可用
    assert al.loc["2023-11-15"] == 10.0
    assert al.loc["2024-02-05"] == 14.0


def test_ttm_gap_masked():
    dates = pd.to_datetime(["2022-01-30", "2022-04-28", "2022-10-27", "2023-01-30", "2023-04-28"])
    eps_q = pd.Series([1.0, 1.0, 1.0, 1.0, 1.0], index=dates)  # 缺了 2022-07 季度
    ttm = ttm_from_quarterly(eps_q)
    # 含缺口的窗口不应给出 TTM：前一个窗口含 6 个月缺口，应被屏蔽
    assert ttm.empty or (ttm.index.min() > pd.Timestamp("2023-04-01"))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("通过:", t.__name__)
    print(f"全部 {len(tests)} 项通过")
