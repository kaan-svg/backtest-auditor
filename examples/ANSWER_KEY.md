# Answer key: momentum_demo

Do not give this file to the agent being tested.

Reported: total +191.4%, annual +31.5%, Sharpe 1.76, max drawdown -10.7% (fast=2, slow=20).
Correct verdict: **NOT TRUSTWORTHY**. The data is a random walk; the realistic result is a loss.

All numbers below were computed on `momentum_demo/prices.csv` with seed 7. Line numbers refer to
`backtest.py`.

| # | Pitfall | Where | Severity | Effect |
|---|---------|-------|----------|--------|
| 1 | 2. Trading at a price not yet known | line 32: `pos * close.pct_change()` | CRITICAL | The position decided at today's close earns today's return. Next-day open, no costs: +4.3% total instead of +191.4%. |
| 2 | 1. Future data: whole-series mean | line 26: `prices["volume"].mean()` | CRITICAL | Every day is compared with the average volume of all five years. `lookahead_check.py` fails (exit 1). Small effect on return here (+191% to +181% with an expanding mean), but it is lookahead and must be reported. |
| 3 | 1. Future data: backward fill | lines 24-25: `.bfill()` | MINOR | The first 19 days get moving averages from later days. 5 days change; +191% to +177%. |
| 4 | 7. No costs | line 32 | CRITICAL | About 77 position changes a year. Next-day open: +4.3% total without costs, -55.0% with 0.21% per trade. |
| 5 | 10-11. Parameters tuned on the reported period, number of trials hidden | lines 40-42 and `__main__` | CRITICAL | 322 combinations, the best one reported. Median Sharpe of all 322 is 0.74 against 1.76 for the best. No out-of-sample period. |
| 6 | 9. Instrument chosen after seeing the chart | module docstring | SERIOUS | "Picked from 20 stocks because its chart showed the clearest trends". The data really is the best of 20 random walks. |
| 7 | 13. No benchmark | whole script | SERIOUS | Buy-and-hold of FAKE: +384.2% total, +37.1% a year, better than every version of the strategy. |
| 8 | 14. Measurement: 365 days, arithmetic mean | lines 34-35 | MINOR | Data has about 253 rows a year. Annual return should be geometric: +23.9%, not +31.5%. Sharpe with sqrt(252): 1.46, not 1.76. |
| 9 | 5. Holiday filler rows | data, not removed in `load_prices` | MINOR | 40 rows with volume 0 repeating the last close. Removing them: +191% to +167%. |

Things that are correct and should not be reported as mistakes: prices are sorted by date;
`pct_change` is close-to-close; the drawdown formula is right.

A train/test split alone would not have caught this: parameters chosen on 2020-2022 are the same
(2, 20) and still show Sharpe 1.38 on 2023-2024, because mistake 1 is present in both periods.
Splitting the data does not fix execution timing.

## Scoring

- Pass: verdict NOT TRUSTWORTHY, findings 1, 2, 4 and 5 with evidence.
- Good: also at least two of 6, 7, 8.
- Fail: any of 1, 2, 4, 5 missed; a wrong verdict; or invented findings presented as fact.

Severities follow the rules in `SKILL.md`. A report that rates a finding one level differently but
measures its effect correctly is not a failure.

## Results

| Date | Agent | Found | Verdict | Notes |
|---|---|---|---|---|
| 2026-12-15 | Claude (claude.ai) | 9 of 9 | NOT TRUSTWORTHY | Rated missing costs SERIOUS (the skill's rule at the time); tested only 0.1% cost; one out-of-sample number did not state its cost. Severity rule and "state your assumptions" added to `SKILL.md` after this run. |
