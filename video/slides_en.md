---
marp: true
theme: default
paginate: true
size: 16:9
backgroundColor: #0f172a
color: #f1f5f9
style: |
  section {
    background: #0f172a;
    color: #e2e8f0;
    font-size: 30px;
    padding: 60px 80px;
    justify-content: flex-start;
  }
  h1, h2 { color: #f8fafc; margin-bottom: 0.6em; }
  strong { color: #fbbf24; }

  section table { border-collapse: collapse; font-size: 26px; width: 100%; }
  section table th,
  section table td {
    background: #1e293b !important;
    color: #e2e8f0 !important;
    border: 1px solid #334155 !important;
    padding: 10px 18px;
  }
  section table th { background: #334155 !important; color: #f8fafc !important; }
  section table tr:nth-child(2n) td { background: #172033 !important; }

  blockquote { border-left: 6px solid #fbbf24; color: #94a3b8; }
  section::after { color: #64748b; }
  .small { font-size: 22px; color: #94a3b8; }
---

<!-- Export: marp 20261128-slides_en-v2.md --pptx (or --pdf / --images png) -->
<!-- Scene 1 -->

# NVDA Buy & Hold **52.5%**
# Strategy Timing **8.5%**

The indicator shows statistical signal — why does trading it lose?

<span class="small">BBT Temperature Experiment · Human Questions + AI Compute · 6 → 56 Tickers · Stats → Real Backtest</span>
<span class="small">Backtest Window: 2011–2026 (3,838 trading days · ~15 years)</span>

---

<!-- Scene 2 -->

## What BBT Actually Is

- Multi-timeframe Bollinger Band "temperature" scoring **Price / P/E** from **-7 to +7**
- **Scoring formula**: Daily breakout × 1 + Weekly breakout × 2 + Monthly breakout × 4
- **Conventions**: Price convention · P/E convention
- **Thresholds**: Overbought ≥ +6 (extreme +7) · Oversold ≤ -6 (extreme -7)

Two questions: ① Can it pick compounders? ② Can it time entries and exits?

---

<!-- Scene 3 -->

## Round 1: 6 Stocks, Flips on Inspection

| Ticker | score=+7 (60d fwd) | score=-7 (60d fwd) |
|---|---|---|
| KO (defensive) | **-3.62%** ✅ mean-reversion | **+9.61%** |
| **NVDA (growth)** | **+12.13%** ⚠️ momentum | **+1.82%** |

Pooled data looks like mean reversion.
**Split by ticker, the direction completely reverses.**

---

<!-- Scene 4 -->

## Trap #1: Pseudo-Replication from State Persistence

- Overbought zones persist for days → **not independent samples**
- Retain only the **first day** per run; run bootstrap tests (resample thousands of times)
- Result: "Overbought is robust" **fails statistical significance**

> First time debugging overturns a conclusion

---

<!-- Scene 5 -->

## Round 2: Stratified Sample to 42 Tickers

19 defensive/value　+　19 growth/momentum　+　4 mixed
Trading days: 23,028 → **142,546**

| Group | Overbought Signal |
|---|---|
| Defensive/value | ✅ Muted forward returns (2 conventions × 3 horizons × hundreds of events) |
| Growth/momentum | ⚠️ Higher returns — **momentum continuation**, opposite direction |

---

<!-- Scene 6 -->

## Trap #2: Circular Reasoning from Hand-Picked Labels

**Fix**: Classify strictly on 2011–2018 data; 2019–2026 completely unseen → true out-of-sample

| Effect | Out-of-Sample Result |
|---|---|
| Growth momentum continuation | ✅ Replicates cleanly |
| Defensive overbought warning | ⚠️ Partially replicates, **weaker** |
| Oversold dip-buying | ❌ **Not significant across 4 rounds** |

<span class="small">Fixed 2 bugs: monthly blocks to filter noise / explicit handling for stocks with insufficient history</span>

---

<!-- Scene 7 -->

## From "Signal" to "Strategy"

Higher conditional return **≠** profitable trading edge

**Rule**: Enter when score ≥ 6 → Exit when score < 6 → Compound CAGR vs. Buy & Hold
**Control**: 14 unselected large-caps (INTC, GE, IBM — past strength, later stalled)

<span class="small">Assumptions: filled at close · commissions/slippage = 0 (already loses heavily) · cash yield = 0% · buy & hold includes dividends</span>

---

<!-- Scene 8 -->

## Results: Underperforms Across the Board

| Group | Buy & Hold CAGR | Strategy CAGR | Times Strategy Wins |
|---|---|---|---|
| Growth/momentum (19) | 30.54% | 7.06% | **0/19** |
| Mixed / mega-cap (4) | 21.80% | 2.44% | **0/4** |
| Defensive/value (19) | 8.90% | 0.59% | 1/19 |
| **Unselected control (14)** | 8.32% | 0.91% | **1/14** |

Failed even on stalled stocks → **not survivorship bias**
In cash >70% of days, missing ordinary trending days that drive long-term compounding.

<span class="small">Price convention shown (P/E convention also loses across the board)</span>

---

<!-- Scene 9 -->

## Testing Backwards: Dip-Buying + Long/Short

| Group | Buy & Hold | Dip-Buying (Long-Only) | Long/Short Rotation |
|---|---|---|---|
| Growth/momentum | 30.54% | 4.80% | **-3.24%** |
| Defensive/value | 8.90% | 3.03% | -0.83% |
| Unselected control | 8.32% | 3.02% | **1.85%** |

**Flip the direction, conclusion holds** — shorting in an uptrending market drags on returns.

<span class="small">Borrow fees not modeled; real-world frictions make shorting worse</span>

---

<!-- Scene 10 -->

## Three Conclusions

1. **Confirmed growth compounder → hold and leave alone**
   Momentum-chasing, dip-buying, and long/short all lose to buy-and-hold.
2. **Defensive overbought signal persists, but weaker**
   Useful cautionary indicator; not developed into a standalone strategy.
3. **Price indicators cannot select compounders**
   Business quality, moat, and management integrity require fundamental judgment.

---

<!-- Scene 11 -->

## Like Searching for the Filament

Edison tested thousands of materials before **carbonized bamboo filament**
Every discarded material narrowed down the search space

**Knowing which paths lead nowhere is a valuable conclusion.**

---

<!-- Scene 12 -->

## Code / Data / Reports

# GitHub link in description

Let us know in the comments if you spot something we got wrong

<span class="small">This video is research documentation and does not constitute financial advice.</span>
