# BBT Temperature Research / BBT 布林温度研究

[中文](#中文) · [English](#english)

一句话结论 / TL;DR：确认是长期成长股就持有不动；价格类技术指标在"挑出成长股"这件事上有
结构性短板，需要基本面判断。/ If it's a confirmed long-term growth stock, hold it.
Quant has a structural blind spot in picking growth stocks in the first place — that
needs fundamental judgment.

视频 / Video: 中文版（B站）<链接待填> · English version (YouTube) <link TBD>

GitHub: https://github.com/quietquantlab/bbt-temperature-research

---

## 中文

### 这是什么

一个基于布林带的"温度"指标（BBT：给价格 / PE 打 -7~+7 的分数），外加一整轮用
Python 做的量化验证——从 6 只股票到 56 只标的，从简单统计到真实交易回测，检验
"这个指标能不能帮你挑成长股、能不能告诉你买卖时机"。

### 两条最终结论

1. **如果已经确认一只标的是长期成长股，持有不要动**——不管用这个指标设计追涨、
   抄底还是多空轮动的买卖规则，都系统性跑输简单的买入持有。
2. **价格类技术指标在"挑出成长股本身"这件事上有结构性短板**——这套框架能测"信号后收益
   是否异于基准"，测不出"这家公司的生意好不好、护城河在不在"，那是基本面判断
   的问题。

完整研究脉络（6只→42只分层抽样→样本外检验→真实策略回测→反向策略补测）、每一步
踩过的坑（状态保持造成的伪重复、手工标签的循环论证）都记录在 [`README.md`](./README.md)
里（这是原来 `bbt_py/` 目录下的主文档，这里保留原名）。

### 怎么跑

```bash
pip install yfinance pandas numpy matplotlib
python test_bbt.py                              # 自测
python bbt_fetch.py AAPL MSFT NVDA KO JPM GOOGL  # 下载/缓存数据（data/ 下已有缓存，可跳过）
python bbt_backtest.py                           # 生成统计报告
python bbt_oos_classify.py                       # 样本外分类检验
python bbt_momentum_strategy.py                  # 真实交易策略回测
```

`data/` 下已经带了 112 个缓存好的价格/EPS csv，不联网也能直接跑统计和回测部分。
`reports/bbt_daily_*.csv`（逐日明细，约 29MB/份）不随仓库带，运行 `bbt_backtest.py`
会在本地重新生成。

### 目录

| 路径 | 内容 |
|---|---|
| `bbt_core.py` | 指标核心：布林带 + score，无网络依赖 |
| `bbt_fetch.py` | 用 yfinance 下载并缓存数据 |
| `bbt_backtest.py` | 统计回测：按 score 分档统计未来收益 |
| `bbt_oos_classify.py` | 样本外检验：训练期分类，测试期验证 |
| `bbt_momentum_strategy.py` | 真实交易回测：追强势 / 抄底 / 多空轮动三种策略 |
| `reports/` | 各阶段生成的 Markdown 报告 + 历史版本存档 |
| `video/` | 这次视频的中英双语脚本和 Marp 幻灯片源文件 |

### 这不是什么

不是一个交易信号或策略推荐。所有回测都不计交易成本、按收盘价假设成交，报告里
反复强调的结论恰恰是"这个指标测出来的统计方向性，不等于照着交易能赚钱"。

---

## English

### What this is

A Bollinger-Band-based "temperature" indicator (BBT: scores price / P/E on a -7 to
+7 scale) plus a full research cycle in Python testing whether it can help pick
growth stocks or time buy/sell decisions — scaling from 6 stocks to 56 tickers, from
simple statistics to real trade-by-trade backtests.

### Two final conclusions

1. **If a stock is confirmed to be a long-term growth stock, hold it and leave it
   alone** — no matter how the indicator is used to design chase-strength,
   buy-the-dip, or long/short rotation rules, all of them systematically
   underperform simple buy-and-hold on these names.
2. **Quant analysis has a structural blind spot in picking the growth stock in the
   first place** — this framework can test whether post-signal returns differ from
   baseline, but it can't tell you whether the underlying business is good or the
   moat holds. That's a fundamental-analysis question.

The full research arc (6 stocks → 42-ticker stratified sample → out-of-sample test →
real strategy backtest → reversed-direction follow-up), including every bug found
along the way (pseudo-replication from state persistence, circular reasoning from
hand-picked labels), is documented in [`README.md`](./README.md) (kept under its
original name from the `bbt_py/` source directory).

### Running it

```bash
pip install yfinance pandas numpy matplotlib
python test_bbt.py                              # self-tests
python bbt_fetch.py AAPL MSFT NVDA KO JPM GOOGL  # fetch/cache data (data/ already has a cache)
python bbt_backtest.py                           # generate the stats report
python bbt_oos_classify.py                       # out-of-sample classification test
python bbt_momentum_strategy.py                  # real trade-by-trade strategy backtest
```

`data/` ships with 112 cached price/EPS CSVs, so the stats and backtest steps run
offline. `reports/bbt_daily_*.csv` (per-day detail, ~29MB each) is not checked in —
`bbt_backtest.py` regenerates it locally.

### Layout

| Path | Contents |
|---|---|
| `bbt_core.py` | Core indicator: Bollinger bands + score, no network dependency |
| `bbt_fetch.py` | Downloads and caches data via yfinance |
| `bbt_backtest.py` | Statistical backtest: forward returns bucketed by score |
| `bbt_oos_classify.py` | Out-of-sample test: classify on train period, verify on test period |
| `bbt_momentum_strategy.py` | Real trade backtest: chase-strength / buy-the-dip / long-short strategies |
| `reports/` | Generated Markdown reports + archived historical versions |
| `video/` | Bilingual scripts and Marp slide sources for this research video |

### What this is not

Not a trading signal or strategy recommendation. Every backtest ignores transaction
costs and assumes fills at the closing price — the conclusion repeated throughout the
reports is precisely that a statistically significant directional signal is not the
same thing as a profitable trading rule.
