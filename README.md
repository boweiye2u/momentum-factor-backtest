# 12-1 Momentum Factor Backtest

A long-only, monthly-rebalanced cross-sectional momentum strategy on US equities, built and backtested on QuantConnect. This project was built to demonstrate applied financial time-series work: signal construction grounded in the academic literature, explicit lookahead-bias mitigation, and honest multi-period validation, including reporting the result when it doesn't clear statistical significance.

**Full backtest code:** [`main.py`](./main.py)

---

## Overview

The strategy implements **12-1 momentum**: rank stocks by their trailing 12-month return, excluding the most recent month, and hold the top decile, equally weighted, rebalancing monthly. This is the classic Jegadeesh-Titman momentum construction, one of the most studied cross-sectional equity factors in the academic literature.

The goal of this project was not to produce the highest possible backtest return. It was to build a correct, defensible pipeline and report what it actually shows, including the limitations.

---

## Methodology

### Universe

- **Coarse filter**, re-evaluated once per month: US equities with `has_fundamental_data = true` and price > $5 (excludes delisted/illiquid junk and penny stocks), ranked by dollar volume, top **200** retained.
- Universe size was reduced from an initial 500 to 200 specifically to stay within free-tier compute limits (QuantConnect enforces a 10-minute-per-timestep hard limit); this is a real infrastructure constraint, stated here rather than hidden.
- `has_fundamental_data` is used purely as a universe-quality gate. The signal itself never uses fundamental data, only price history.

### Signal: 12-1 momentum

$$R_{i,t} = \frac{P_{i,t-1}}{P_{i,t-12}} - 1$$

Return from ~12 months ago to ~1 month ago, deliberately excluding the most recent month. The skip-month exists because short-horizon returns are dominated by effects that are distinct from, and opposite in sign to, momentum: bid-ask bounce (microstructure noise), short-term overreaction correction, and forced-liquidity snapback. These effects concentrate in the most recent ~month and fade by month 2, while genuine underreaction-driven drift dominates the 2-12 month range.

### Portfolio construction

- At each monthly rebalance: rank the universe by momentum score, split into deciles, take the **top decile**.
- **Equal-weighted, long-only.** Long-only was a deliberate choice: shorting requires modeling borrow costs and margin realistically, which this project does not attempt. Reporting an unrealistic short leg would overstate the strategy's real-world viability.
- Rebalance fires monthly, 30 minutes after market open, avoiding the wider spreads typical in the first minutes of trading.

### Lookahead-bias mitigation

- `self.history()` only returns data strictly before the current simulated time; no future data is accessible by construction.
- Universe selection is re-evaluated using only point-in-time coarse data available on that date.
- Trades are guarded on `has_data`, `price > 0`, and `is_tradable` before execution, preventing the algorithm from acting on securities that are not yet live, delisted, or halted, real data-availability edge cases (confirmed during development via a QC `is_tradable` runtime error) rather than corner cases the model is allowed to ignore.

---

## Validation approach

This strategy has **no fitted parameters**, the lookback window, skip-month, decile cutoff, and rebalance frequency were fixed from theory and literature convention, not optimized against backtest performance. Purged/embargoed k-fold cross-validation, the standard technique for financial ML, addresses a specific failure mode in *fitted* models (label leakage across a train/test boundary) and does not apply here, there is no training step for it to protect.

The correct validation for a fixed, rule-based signal is instead: **run the identical, unmodified strategy across multiple non-overlapping historical periods** and report whether performance holds up. Three roughly equal, back-to-back, non-overlapping 4-year windows were used, chosen for equal length and because they happen to span distinct market regimes (2020 COVID crash in Period 2, 2022 rate-hike/Ukraine drawdown in Period 3), not cherry-picked for favorable results. No code changed between runs beyond the backtest start/end dates.

---

## Results

| Metric | Full 2013–2024 | Period 1 (2013–16) | Period 2 (2017–20) | Period 3 (2021–24) |
|---|---|---|---|---|
| CAGR | 17.46% | 10.99% | 21.13% | 13.12% |
| Max drawdown | 47.0% | 21.6% | 34.9% | 46.4% |
| Sharpe ratio | 0.57 | 0.55 | 0.67 | 0.36 |
| Sortino ratio | 0.59 | 0.58 | 0.63 | 0.41 |
| Portfolio turnover | 2.15% | 2.14% | 2.08% | 2.12% |
| Total trades | 1,751 | 543 | 539 | 578 |
| p-value (excess return vs. SPY) | 0.23 | 0.335 | 0.217 | 0.493 |

![Strategy equity curve, full period](./results/equity_curve_full.png)

![Equity drawdown, full period](./results/drawdown_full.png)

### Reading these results honestly

The strategy was **Sharpe-positive in every period tested**, and no period produced an implausibly high Sharpe ratio (values above ~3 would suggest a lookahead bug rather than a real edge; none of these come close). That consistency is a genuine, non-trivial finding, this isn't a strategy that only worked in one lucky stretch.

At the same time, the **p-value exceeded the conventional 0.05 significance threshold in every single period**, including the full sample. This means the observed outperformance over the benchmark (SPY) cannot be statistically distinguished from noise at conventional confidence levels, in any window tested. Probabilistic Sharpe Ratio, a stricter, sample-size-aware statistic, independently reinforces the same conclusion.

There is also a visible **decline in risk-adjusted performance over time** (Sharpe 0.55 → 0.67 → 0.36 across the three periods, with Period 3 also showing the weakest significance). Two honest interpretations, not mutually exclusive: this is consistent with the well-documented pattern of momentum's edge shrinking in more recent decades as more capital has crowded into the same signal; it may also simply reflect that three 4-year windows is a small sample, not enough to cleanly distinguish genuine decay from noise.

**Bottom line**: the strategy shows a consistent, modestly positive, risk-adjusted return across three independent market regimes, without ever reaching statistical significance against the benchmark. That is the actual, complete result, reported as such rather than rounded up to "this strategy works."

---

## Limitations

- No transaction cost or slippage model; turnover is reported (~2.1-2.15% per rebalance) so a reader can gauge realistic cost impact, but it is not deducted from the reported returns.
- Universe capped at 200 stocks due to free-tier compute limits, not a liquidity-driven design choice at that specific size.
- Single-factor test (momentum only); no comparison against other factors or a multi-factor model.
- Only three sub-periods; not enough independent windows to statistically confirm the apparent performance decay.
- Long-only construction avoids short-side realism problems but means the reported returns include full long-equity market exposure (beta ≈ 1.08), not a market-neutral "pure alpha" result.

---

## Tech stack

- **QuantConnect** (cloud IDE, LEAN engine), Python
- Backtest period: 2013-01-01 to 2024-12-31, daily resolution
- No external data purchases; QuantConnect's included US equities dataset

---

## What this project demonstrates

A complete, defensible quantitative research workflow: translating an academic factor into working code, explicitly reasoning through and mitigating lookahead bias, choosing a validation scheme appropriate to a rule-based (not fitted) signal, and reporting results, including a null statistical-significance finding, without overstating what the data supports.
