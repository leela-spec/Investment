# How the scores, the risk budget and the confidence are built, and why

Self-contained description of the system the research is about. Everything here is read from the working code and the original design notes, as of 2026-12-10.

## Principle

- The owner is a private investor, not a developer. He wants one repeatable weekly number that says how much risk to run, instead of traffic lights or gut feeling.
- Every number is computed by plain deterministic code. A language model only writes words about finished numbers.
- Everything is continuous (0 to 100, or -1 to +1). The design rules out red, amber and green lights.
- Everything is explainable: each weekly result stores the inputs that produced it, so the report can say why a number moved.
- Method, direction and lookback of each indicator are frozen and versioned, so history stays comparable.
- The design came from an AI-written blueprint of a seminar's investment process. The weights and the regime scaler values are Phase 1 defaults ("equal weights, tune later"). The owner never reviewed or tuned them.

## Step 1: score each of the 22 series, 0 to 100

Higher score always means more supportive of taking risk.

- Percentile method: percent of the last 156 weeks (3 years) with a value at or below today's value. Inverted when a high value is bad.
- Z-score method: z = (today - mean of last 104 weeks) / standard deviation, then score = 50 x (tanh(z / 2) + 1), clipped to 0..100. Inverted when a high value is bad.
- Band method: fixed value bands mapped to scores, for example a 10y-2y yield curve below 0 scores 20 and 1.0 or above scores 90.
- Cadence: weekly, as of each Friday, using the last value on or before that Friday.

## Step 2: group the series into 8 modules

module score = weighted mean of its member scores (weights sum to 1 inside each module; see the weights file).

| Module | Members and weights |
|---|---|
| GrowthRisk | T10Y2Y 0.5, T10Y3M 0.5 |
| RatesLiquidity | DGS10 0.4, NFCI 0.3, DFF 0.3, US10Y_STOOQ 0 (a cross-check of DGS10) |
| FX | DTWEXBGS 0.5, EURUSD 0.5 |
| Credit | HY_OAS 0.5, IG_OAS 0.5 |
| EquityRisk | VIXCLS, SPX, NDX, RUT, DAX, 0.2 each |
| Liquidity | WALCL 0.5, WRESBAL 0.5 |
| Fundamentals | UMCSENT 0.5, ICSA 0.5 |
| Commodities | WTI 0.34, GOLD 0.33, COPPER 0.33 |

## Step 3: the stance vector (tilts)

tilt = clip((module score - 50) / 50, -1, +1). Each module owns one stance dimension: equity, duration, growth, credit, liquidity, usd, commodities, fundamentals. A module score of 50 is neutral (tilt 0).

## Step 4: the base risk budget

Purpose in the owner's words: "how much risk can I run?" as one continuous number instead of traffic lights.

- base risk budget = sum over the 8 modules of (module weight x module score). All 8 modules weigh 12.5%.
- Original design intent: a weighted blend of "risk-on capacity" modules, with the weights to be tuned later. They were never tuned.

## Step 5: the regime and its scaler

- The regime is classified from 16 weekly closes of one benchmark, the S&P 500, not from the 22 series.
- overlap_index = 1 - efficiency ratio, where efficiency ratio = |net move| / total absolute weekly moves over the 16 weeks. Also computed: swing structure from local pivots, retracement ratio, and the acceleration of recent versus prior volatility.
- Rule order: CHOPPY if overlap_index is 0.7 or higher (or retracement 0.8 to 1.0 with overlap 0.6 or higher); MOMENTUM if volatility acceleration is 1.5 or higher and overlap 0.35 or lower; TRENDY if overlap 0.4 or lower (or confirmed swings with overlap 0.5 or lower); otherwise UNCERTAIN. A flip needs two consecutive weekly confirmations unless the confidence is 80 or higher.
- Scaler: CHOPPY 0.50, TRENDY 1.00, MOMENTUM 0.75, UNCERTAIN 0.40. The values come from a seminar-derived rule module and are applied as given.
- Final risk budget = base risk budget x scaler. Example 2026-12-04: base 53.8 x 0.5 = 26.9.
- Planned but not built: a drawdown governor that would cap the budget (NORMAL 100, CAUTION 70, RECOVERY 40, DEFENSIVE 25).

## Step 6: the confidence (0 to 100)

Purpose: "how much should I trust this score this week?"

- Original blueprint formula: confidence = 0.45 x data quality + 0.35 x signal stability + 0.20 x coherence with neighbours.
- Implemented: confidence = 0.60 x data quality + 0.40 x signal stability. Coherence has weight 0 because it double-counted the separate contradictions engine and inflated single-member modules.
- Data quality = 100 while the series is fresh (age within its allowed lag: 10 days for daily series, 14 for weekly, 45 for monthly). Beyond that it falls by 55 points per extra multiple of the allowed lag, with a floor of 20.
- Signal stability = 100 x exp(-v / 10), where v is the standard deviation of the weekly score changes over the last 8 weeks.
- A module's confidence is the weighted mean of its members' confidence. The overall confidence is the module-weighted mean.
- Machine B (the portfolio side) stops new buys when the overall confidence falls below 50 or the regime is UNCERTAIN.

## Step 7: contradictions

Small rules in a config file flag disagreement, for example "EquityRisk at 70 or higher while Credit is at 40 or lower" is a high-severity contradiction. They do not change the tilts; they are listed in the report.

## What is known about how well it works (own checks, 2026-12-10)

- The arithmetic reproduces by hand from raw data.
- 9 of the 22 series currently hold frozen placeholder values from July 2026 (see the catalog file; the FRED key that would fix this is not set yet). Placeholder-based modules: Credit, Liquidity and Fundamentals fully, FX half, RatesLiquidity 60%. The owner's ruling: this is acceptable for now; it is a data-connection task, not a design problem. Treat the 240-week histories of those 9 series as placeholder-based.
- A backtest of the regime scaler on 2,971 weekly S&P 500 closes found 22.9% regime accuracy and results no better than a constant half position (max drawdown -34.8% versus -33.8%, Sharpe 0.446 versus 0.467). It tests the scaler only, not the 8-module score.
- Module-level history in the database covers only 11 weeks; the module files in this pack were recomputed for every week from the stored series scores with the same weights.
