# Backtest pitfalls

Each pitfall: what it is, how to find it in code or results, why it matters, how to fix it.
They are grouped by the audit steps in `SKILL.md`.

---

## Timing and lookahead

### 1. Signals that use future data

**What:** A signal for day *t* uses information that only exists after day *t*.

**Look for:**
- `shift(-n)` with negative n anywhere in signal code
- statistics over the whole series: `df["close"].mean()`, `std()`, `max()`, z-scores, min-max
  scaling or a fitted model computed on all rows, then used row by row
- `bfill` / `fillna(method="bfill")` on anything a signal reads
- `rolling(..., center=True)`
- labels, targets or "future return" columns that leak into features
- resampling (`resample("W").last()`) joined back to daily data without a shift
- fundamental or event data stamped with the period it describes rather than the date it was published

**Why:** The strategy reacts to moves before they happen. Results can look excellent and mean nothing.

**Check:** Change prices after a cut-off date (multiply by 0.3, then by 3) and recompute the signals.
Every signal on or before the cut-off must stay the same. Do this at several cut-offs.
`scripts/lookahead_check.py` does this for a signal function.

**Fix:** Compute every statistic with expanding or rolling windows that end at *t*; shift anything
derived from period data to the date it became available.

### 2. Trading at a price that was not yet known

**What:** The signal uses day *t*'s close, and the trade is filled at day *t*'s close (or open, or
any price of day *t* that comes before the close).

**Look for:** `returns = signal * close.pct_change()` with no shift; `position = signal` instead of
`position = signal.shift(1)`; fills at `close[t]` when the signal reads `close[t]`.

**Why:** You cannot know today's close and trade at it. The day's move in the direction of the
signal is counted as profit.

**Fix:** Execute at the next bar: next day's open is the realistic default; next day's close is
conservative. Measure how much the result changes: the difference is the size of the error.

### 3. Tests that cannot catch lookahead

**What:** There is a lookahead test, but it would pass a cheating strategy.

**Look for:** Tests that change the future at a single point, or by a small random amount, or only
once. A strategy using `shift(-1)` can pass such a test by chance.

**Fix:** Write a deliberately cheating strategy and check that the test fails on it. If it does not,
the test is not a test.

---

## Data

### 4. Unadjusted prices

**What:** Prices are not adjusted for splits, bonus issues and dividends.

**Look for:** Single-day moves of roughly -50%, -33%, -90% on ex-dates; raw "Close" columns where
"Adj Close" or an adjusted series exists.

**Why:** A split looks like a crash; signals fire on it and returns are wrong.

**Fix:** Use adjusted prices for returns and signals. Raw prices are still needed for things like
minimum lot sizes or price limits.

### 5. Filler rows and gaps

**What:** Rows for days the market was closed (holidays) with zero volume and a flat price, or
missing days treated as zero-return days.

**Look for:** Rows where volume is 0 and open = high = low = close; dates on public holidays.

**Why:** Flat filler days lower volatility, raise the Sharpe ratio, and let a strategy trade on a
day the exchange was closed.

**Fix:** Drop filler rows; report gaps longer than a normal holiday instead of filling them.

### 6. Scale changes, time zones, duplicates

**What:** Redenominations or index re-basings (a value divided by 100 overnight), duplicated dates,
time-zone shifts that move a bar to the wrong day.

**Look for:** One-day changes larger than ~20x; duplicated index values; intraday data in UTC
compared with a local-time signal.

**Fix:** Detect and rescale scale changes; de-duplicate; convert all timestamps to the exchange's
time zone before aligning.

---

## Costs

### 7. Missing or unrealistic costs

**What:** No commission, taxes, spread or slippage; or costs on entries only; or a flat cost
per trade that ignores trade size.

**Look for:** Where trades are detected (changes in position) and whether a cost is subtracted there,
on both buys and sells.

**Why:** A strategy that trades often can lose its whole edge to costs. Buy-and-hold pays almost none.

**Fix:** Charge commission + taxes + slippage on every buy and sell. Report results with and without
costs, and the cost paid in money. Test sensitivity: double the cost and see whether the conclusion holds.

---

## Universe and selection

### 8. Survivorship

**What:** The universe contains only instruments that still exist today.

**Look for:** Lists of tickers taken from a current index, a current screener or "the stocks I know".

**Why:** Companies that went bankrupt or were delisted are missing; the average stock looks better
than it was.

**Fix:** Use point-in-time index membership, or at least state the bias. Note any instruments with
missing data: they are often the ones that left.

### 9. Choosing the instrument after seeing its chart

**What:** The backtest is run on an instrument picked because it did well (or is famous now).

**Why:** Buy-and-hold of a big winner is hard to beat, and a strategy that worked on one stock says
little.

**Fix:** Choose instruments with a rule that only uses data from before the test period (for example,
liquidity in the year before), and report results across all of them.

---

## Overfitting

### 10. Tuning on the reported period

**What:** Parameters were chosen because they gave the best result on the same data that is reported.

**Look for:** Grid searches, "optimised" parameters, unusual specific values (a 17/43 moving average),
results only for the best combination.

**Why:** With enough combinations one always looks good by chance.

**Fix:** Choose on a train period, report on a later test period never used for choosing. Better:
walk-forward (re-choose every year with past data only, apply to the next year).

### 11. Hidden number of trials

**What:** Many strategies, assets, periods or parameter sets were tried, and only the best is shown.

**Look for:** Notebooks with many commented-out variants; "after trying several approaches...".

**Fix:** Report how many variants were tried. The more were tried, the higher the bar for the best one.
Check whether train rank predicts test rank (rank correlation near 0 means the choice was noise).

### 12. Test period too short or one regime

**What:** The out-of-sample period is a few months, or a single bull market.

**Fix:** Several years, several market conditions; report results year by year, not only the total.

---

## Benchmark and measurement

### 13. Missing or wrong benchmark

**What:** The strategy is compared with nothing, or with cash, or with an index that does not match
what it trades.

**Fix:** Always compare with (a) buy-and-hold of the same instrument over the same days, with the same
costs, (b) a broad index, (c) a risk-free rate. A strategy that does not beat holding the same
instrument adds nothing but trades.

### 14. Measurement errors

**What:** Annualising with the wrong day count; mixing trading-day and calendar-day scales; Sharpe
with a zero risk-free rate in a high-rate currency; drawdown measured on a sampled curve; a metric
undefined (no trades, zero variance) shown as a number.

**Fix:** Use one time scale throughout; state the risk-free rate; show "no trades" instead of a number
when a metric is undefined; check numbers against a hand-computed small example.

### 15. Nominal returns under high inflation

**What:** Returns in a currency with high inflation are reported as if they were real gains.

**Fix:** Report next to inflation, a deposit rate or a hard-currency benchmark; compare strategies with
each other only within the same currency.
