# BBT Research Video Script (English / YouTube Version) · Finalized

> Purpose: Script aligned 1-to-1 with `20261128-slides_en-v2.md` (marked with `<!-- Scene N -->`).
> For pure voiceover / TTS text without scene labels, use `20261128-voiceover_en-v2.txt`.
> All backtest data, dates, and execution assumptions verified against codebase and reports.
> Target runtime: 7-9 minutes (~150 words/minute).

---

## Scene 1 · Opening Hook

[Visual: NVDA equity curve — Buy & Hold vs. Strategy side-by-side, or large typography contrast card]

Narration:

NVIDIA: Buy and hold, 52.5% annualized return. Trade the exact same stock using a quant technical indicator, and your return drops to 8.5%.

Oddly enough, the indicator has genuine statistical signal. So where is the catch? That's what this video is about.

First, a quick note on how this was done: I asked the questions and poked holes; AI wrote the code and crunched the numbers. We scaled from 6 stocks to 56, from simple conditional statistics to trade-by-trade backtests, overturning our own conclusions several times along the way. This isn't a "secret winning formula." It's a systematic process of elimination — ruling out plausible-sounding ideas that don't hold up in practice.

[Subtitle Card] Backtest period: 2011–2026 (Aug 1, 2011 to Nov 3, 2026, 3,838 trading days, ~15 years)

---

## Scene 2 · What BBT Actually Is

[Visual: bbt.pine indicator chart screenshot + formula summary card]

Narration:

BBT is a multi-timeframe "temperature" indicator built on Bollinger Bands. It scores price and price-to-earnings ratios from -7 to +7, calculated as a weighted sum of daily, weekly, and monthly breakout states. Scores of +6 and +7 indicate overbought conditions, while -6 and -7 indicate oversold. Throughout this study, we test both price and P/E conventions.

This research answers two questions: First, can BBT help you identify great growth stocks worth holding long term? Second, can it tell you when to buy and when to sell?

[Formula & Rule Card] Scoring formula: Daily breakout × 1 + Weekly breakout × 2 + Monthly breakout × 4 (+1 for upper break, -1 for lower break, 0 on return to middle band). Range: -7 to +7. Overbought threshold: ≥ +6 (extreme +7); Oversold threshold: ≤ -6 (extreme -7).

---

## Scene 3 · Round One: 6 Stocks, Flips on Inspection

[Visual: NVDA vs. KO comparison table, highlighting NVDA]

Narration:

We started with six prominent stocks: Apple, Microsoft, NVIDIA, Coca-Cola, JPMorgan, and Google, evaluating 15 years of daily scores against forward 5, 20, and 60-day returns.

Pooled together, the data looked like textbook mean reversion: the more extreme the score, the more forward returns drifted back toward average. The overbought side looked remarkably stable.

However, when you break it down by individual ticker, that story falls apart. For a defensive stock like Coca-Cola, 60-day returns after an overbought reading averaged minus 3.6%, while oversold readings averaged plus 9.6%, matching mean-reversion intuition. But NVIDIA did the exact opposite: after hitting plus 7, its 60-day returns averaged positive 12.1%, while after minus 7, it barely gained 2%. The exact same indicator generated completely opposite outcomes depending on which stock you tested.

[Data Card] KO after +7: -3.62% 60d avg (price convention -3.06%); after -7: +9.61% (price convention +10.02%). NVDA after +7: +12.13% (price convention +13.72%).

---

## Scene 4 · Trap #1: Pseudo-Replication from State Persistence

[Visual: Bootstrap confidence interval chart]

Narration:

There's a deeper statistical problem here. Once this indicator enters an overbought zone, it often stays there for many consecutive days. Those aren't independent events — they're the same event counted multiple times, artificially inflating sample size.

We corrected this by keeping only the first day of each run as a single independent event, then ran bootstrap significance tests — repeatedly resampling the data thousands of times to see if the pattern was just luck.

The result? That initial impression of a robust overbought signal fell apart statistically. This was the first time debugging overturned our conclusion. It wouldn't be the last.

---

## Scene 5 · Round Two: Scaling to 42 Stocks with Stratified Sampling

[Visual: 42-ticker breakdown by group + overbought signal table]

Narration:

Six stocks was too small a sample, and our hunch that defensive and growth stocks behave oppositely hadn't been rigorously tested. So we scaled up along that exact line: 19 defensive and value stocks, 19 growth and momentum stocks, plus 4 mixed large-caps — 42 stocks in total, expanding the dataset from 23,000 trading days to over 140,000.

The outcome: on defensive stocks, the overbought warning signal proved remarkably robust across both conventions, three time horizons, and hundreds of independent events. After overbought signals, forward returns were consistently muted.

Growth stocks told the opposite story: on the price convention, overbought readings actually signaled higher forward returns. This was momentum continuation, not mean reversion — the exact opposite of defensive stocks.

---

## Scene 6 · Trap #2: Circular Reasoning from Hand-Picked Labels

[Visual: Train period 2011–2018 / Test period 2019–2026 timeline diagram]

Narration:

Yet another logical flaw remained: we had hand-labeled these stocks based on industry sectors. If those labels were assigned with the benefit of hindsight, showing that categorized signals become significant proves nothing.

To fix this, we conducted a genuine out-of-sample test: we classified each stock as trend-following or mean-reverting using only 2011 to 2018 price data, then tested whether that classification predicted behavior from 2019 to 2026. The classification process never saw a single day of test data.

We resolved two code issues along the way: daily data was too noisy and required monthly blocks for reliable autocorrelation; and two newer stocks lacked sufficient training history, causing NaN values that our script misclassified. We added an explicit rule to skip classification when data is insufficient.

The out-of-sample result: growth stock momentum continuation replicated cleanly. The defensive overbought warning partially replicated, though weaker than under hand labeling. Meanwhile, the oversold dip-buying signal failed to reach significance across four consecutive rounds of testing.

---

## Scene 7 · From "Signal" to "Strategy": The Real Question

[Visual: Backtest execution rules card]

Narration:

Up to this point, we had only measured average returns following a signal. But whether a signal produces statistical differences and whether trading on it actually makes money are two entirely different questions.

My initial idea was simple: identify great growth stocks, buy them, and hold for 10 or 20 years. But that requires knowing who the winners are in advance. So we isolated a narrower question: given that the indicator has statistical signal, can using it to time entries and exits beat simple buy-and-hold?

The rule was straightforward: buy at the close when the score enters overbought, sell at the close when it drops out, compound those holding episodes, and compare directly against buy-and-hold.

To avoid picking only past winners, we added an unselected control group of 14 large caps — companies like Intel, GE, and IBM with long histories and past strength that later stalled.

Crucially, we haven't deducted commissions or slippage. The strategy trades far more frequently than buy-and-hold, so deducting friction will only widen its losses.

[Rules & Assumptions Card] Signals confirmed at close and filled at close; commissions and slippage not deducted (strategy already loses heavily); cash return during flat periods set to 0%; buy-and-hold uses total return with dividend adjustments (adj_close).

---

## Scene 8 · Results: Underperforms Across the Board

[Visual: Four-group comparison table, highlighting 0/19 and 0/4 columns]

Narration:

The results were decisive.

Across 19 growth stocks, buy-and-hold delivered an average annualized return of 30.5%, while the timing strategy managed only 7.1%. Not a single stock beat buy-and-hold — zero out of 19. On 19 defensive stocks, buy-and-hold returned 8.9% versus 0.6% for the strategy, with only one winner. On the 14 unselected control stocks, buy-and-hold gained 8.3% versus 0.9% for the strategy, again with only one winner. Even on the 4 mixed mega-caps, including Apple and Microsoft, buy-and-hold gained 21.8% while the strategy gained 2.4% — another clean sweep.

Even on stocks that stagnated for years, this timing rule failed to add value. The strategy's underperformance wasn't caused by survivorship bias.

Why did it lose by so much? Because the overbought state only covers 17% to 31% of trading days. The strategy sits in cash over 70% of the time. Sitting in cash may result in a smaller maximum drawdown, but the cost is devastating: it misses the bulk of long-term compounding. Most gains occur during ordinary trending days that never reach extreme indicator levels.

[Data Note] Table reflects price convention. The P/E convention similarly lagged across the board: Growth 33.6% vs. 1.4%, Defensive 9.0% vs. 0.02%, Control 10.6% vs. 2.2%.

---

## Scene 9 · Testing it Backwards: Dip-Buying + Long/Short

[Visual: Reverse strategy table, highlighting negative CAGR rows]

Narration:

Reflecting on this, we wondered if we had tested backwards. The classic textbook use of Bollinger Bands is to buy oversold and sell overbought. Furthermore, US equities can be shorted, so we tested a long-short rotation: going short upon exiting a long position.

Flipping the direction didn't change the outcome. On growth stocks, dip-buying returned 4.8% annualized, long-short rotation lost 3.2% per year, while buy-and-hold returned 30.5%. On defensive stocks, long-short was also negative. On the 14 control stocks, long-short returned just 1.9% versus 8.3% for buy-and-hold.

And that's before factoring in borrow fees or shorting friction. This isn't a software bug. In a market with an upward structural drift, shorting is almost guaranteed to drag on performance — that is the fundamental cost of shorting during a bull market.

[Rule Note] Long/short test excludes borrow fees and availability constraints; real-world frictions make results worse.

---

## Scene 10 · Three Conclusions

[Visual: Three conclusions appearing sequentially]

Narration:

Having tested both directions across three strategy variants, three robust conclusions remain:

First: if you've identified a genuine long-term compounder, buy it and leave it alone. Whether you chase momentum, buy dips, or rotate long and short, timing rules systematically lag buy-and-hold. Higher conditional returns after a signal do not translate into a tradeable edge.

Second: the indicator isn't useless. On defensive stocks, the overbought warning effect persists out of sample, albeit weaker. It serves as a sensible caution against chasing highs, though we didn't construct a standalone trading strategy around it.

Third: price-based technical indicators cannot pick compounders. They can show whether forward returns differ conditionally from baseline, and even that requires rigorous bootstrap testing to verify. But they cannot evaluate business models, competitive moats, or management integrity. Identifying companies that compound over decades remains fundamentally a business judgment.

---

## Scene 11 · Closing: Like Searching for the Filament

[Visual: Filament illustration or stark typography card]

Narration:

Thomas Edison tested thousands of materials before settling on carbonized bamboo filament. None of those discarded attempts were wasted effort — each failure narrowed the search space.

This project followed the same path: from 6 stocks to 56, from hand labels to out-of-sample validation, from momentum chasing to dip-buying and long-short rotation. We didn't uncover a rule that beats buy-and-hold. But each test confirmed a path that doesn't work, and explained why.

Knowing which paths lead nowhere is itself a valuable conclusion.

---

## Scene 12 · Code Repo & Disclaimer

[Visual: GitHub repo landing page; disclaimer at footer]

Narration:

All the code and research reports from this study are available on GitHub, linked in the description. If you spot any flaws in our methodology, let us know in the comments.

We'd also love to hear from you: when you hold a stock you have high conviction in, do you strictly buy and hold, or do you still try to swing trade around your position?

This video is for research purposes only and does not constitute financial advice.

[Repo Note] GitHub repository provides reproduction code, backtest scripts, and derivative reports. Raw market CSVs are omitted to comply with data terms; scripts fetch data directly.
