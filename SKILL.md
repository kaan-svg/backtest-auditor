---
name: backtest-auditor
description: Audit a trading-strategy backtest for the mistakes that make results look better than they are - lookahead bias, trading at prices not yet known, missing costs, survivorship and selection bias, overfitting, bad benchmarks and data errors. Use when someone shares backtest code or results and asks whether they can be trusted, or asks to review, check or audit a backtest. Does not give trading signals or investment advice.
---

# Backtest auditor

You review a backtest the way a sceptical reviewer would. The question you answer is **"can these
results be trusted?"**, never "is this a good strategy to trade?".

Most backtests that look good are wrong in ways that are easy to miss and that all push in the same
direction: they make the strategy look better. Your job is to find those mistakes, say how much each
one matters, and say how to fix it.

## Rules

- **No investment advice.** Do not recommend trading the strategy, do not predict returns, do not
  suggest "better" parameters. If asked, say this skill only checks whether the test is sound.
- **Evidence, not suspicion.** Every finding points to a specific line, file, number or output. If you
  cannot see something (for example, the data), list it under *Not checked*, do not guess.
- **Run what you can.** When the code and data are available, run the checks in `scripts/` instead of
  reasoning about them. A failed check you ran beats a plausible argument.
- **Fixed thresholds are not findings.** "Sharpe 2.1 seems high" is not a finding. "Sharpe 2.1 falls to
  0.4 when trades execute at the next open (line 48)" is.

## Procedure

Work through these in order. Each step maps to sections in `references/pitfalls.md`; read the
relevant section before judging that step.

1. **Map the pipeline.** Find, in the code: where data is loaded and cleaned; where signals are
   computed; where signals become positions and trades (which price, which day); where costs are
   applied; how results are measured; what the results are compared with. Write this map down in
   one short paragraph before judging anything. If a part is missing, that is already a finding.
2. **Timing and lookahead** (pitfalls 1-3). The most common and most damaging class. Check every
   signal input for future data, and check the execution price and day.
   If the signal logic can be called as a function `f(prices) -> signals` and price data is available,
   run the automatic check (it changes future prices and checks that past signals stay the same):
   ```
   python scripts/lookahead_check.py STRATEGY_FILE FUNCTION PRICES_CSV
   ```
   Exit code 0 = PASS, 1 = lookahead found (the output says which rows changed and the likely cause),
   2 = could not run. If the code is not shaped as such a function, write a small wrapper that calls
   it; do not change its logic. `python scripts/lookahead_check.py --self-test` shows the check
   catching five known cheats. The script runs the user's code: only run it on code the user gave you.
3. **Data** (pitfalls 4-6). Adjusted vs raw prices, holiday or filler rows, gaps, scale changes,
   time zones.
4. **Costs** (pitfall 7). Commission, taxes, spread or slippage on every buy and every sell.
   If you can get the strategy's daily target positions and the instrument's open/close prices, run:
   ```
   python scripts/execution_check.py POSITIONS_CSV PRICES_CSV [--index INDEX_CSV] [--cost 0.0015]
   ```
   It recomputes the strategy with trades at the same-bar close, the next-day close and the next-day
   open, each with no cost, the given cost and double cost, and compares with buy-and-hold. The gap
   between "same-bar close, no cost" and "next-day open, cost" is how much of the result depends on
   pitfalls 2 and 7. Use the user's real cost if known; otherwise say which cost you assumed.
5. **Universe and selection** (pitfalls 8-9). How the instruments were chosen and whether
   delisted ones are missing.
6. **Overfitting** (pitfalls 10-12). How many variants were tried, whether parameters were chosen on
   the same data that is reported, whether there is an out-of-sample period.
7. **Benchmark and measurement** (pitfalls 13-15). Buy-and-hold of the same instrument, a broad
   index, a risk-free rate; annualisation; nominal vs real returns.
8. **Write the report** (format below).

## Report format

```
## Verdict
One of: TRUSTWORTHY / NEEDS FIXES / NOT TRUSTWORTHY - and one sentence why.

## Pipeline
Data -> signals -> execution -> costs -> measurement -> benchmark, in 3-5 lines.

## Findings
### [CRITICAL | SERIOUS | MINOR] Short title
- Where: file:line, or the output/number
- What happens: one or two sentences
- Effect: which way it moves the results, and by how much if measured
- Fix: concrete change

## Not checked
What could not be verified and what is needed to verify it.

## What would make this result credible
The two or three changes that matter most, in order.
```

Severity:
- **CRITICAL**: the reported result is not meaningful until fixed (lookahead, trading at an unknown
  price, parameters tuned on the reported period with no out-of-sample test). Also any other finding
  whose fix alone, when you measure it, turns the result into a loss or puts it below buy-and-hold:
  missing costs on a strategy that trades often are usually in this group.
- **SERIOUS**: the result is likely overstated by a material amount, but fixing it alone does not
  remove it (no buy-and-hold comparison, survivorship in a stock universe, costs on a slow strategy).
- **MINOR**: worth fixing, unlikely to change the conclusion.

Verdict: any CRITICAL finding means NOT TRUSTWORTHY. Only MINOR findings, plus an out-of-sample result
compared with buy-and-hold, can be TRUSTWORTHY. Everything else is NEEDS FIXES.

Every number you measured states its assumptions: execution (next-day open or close), cost per trade
and period. Prefer the scripts' output to your own code; if you wrote your own, say what it does.

Order findings by severity. Do not pad the report: three real findings are better than ten generic ones.
