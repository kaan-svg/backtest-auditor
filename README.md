# backtest-auditor

[![tests](https://github.com/kaan-svg/backtest-auditor/actions/workflows/tests.yml/badge.svg)](https://github.com/kaan-svg/backtest-auditor/actions/workflows/tests.yml)

An agent skill that checks whether a trading backtest can be trusted.

Most backtests that look good are wrong in ways that are easy to miss, and the mistakes almost always
push in the same direction: they make the strategy look better than it is. This skill makes an AI
agent (Claude, or any agent that reads `SKILL.md` files) review backtest code and results the way a
sceptical reviewer would, run checks instead of guessing, and write a report with a verdict, the
evidence for each finding and how to fix it.

It does not say whether a strategy is good to trade, does not suggest parameters and does not give
investment advice. The only question it answers is whether the test is sound.

## What it finds: an example

`examples/momentum_demo/backtest.py` reports a moving-average strategy:

```
Total return +191.4%, annual +31.5%, Sharpe 1.76, max drawdown -10.7%
```

The prices are synthetic random walks, so there is nothing to predict. Recomputed by the skill's
scripts:

| Version | Total return |
|---|---|
| As reported: trade at the close that produced the signal, no costs | +191.4% |
| Trade at the next day's open, no costs | +4.3% |
| Trade at the next day's open, 0.21% cost per trade | -55.0% |
| Buy-and-hold of the same stock | +384.2% |

It also contains lookahead in a volume filter, 322 parameter combinations with only the best one
reported, a stock chosen after looking at its chart, annualisation with 365 days and holiday filler
rows. The full list, with line numbers and the effect of each, is in
[`examples/ANSWER_KEY.md`](examples/ANSWER_KEY.md).

## What it checks

15 pitfalls in six groups, each with what to look for, why it matters and how to fix it
([`references/pitfalls.md`](references/pitfalls.md)):

- **Timing:** future data in signals (`shift(-1)`, whole-series statistics, backward fill, centred
  windows, publication dates), trading at a price not yet known, tests that cannot catch lookahead
- **Data:** unadjusted prices, holiday filler rows and gaps, scale changes, time zones, duplicates
- **Costs:** commission, taxes, spread and slippage on every trade
- **Universe:** survivorship bias, choosing instruments after seeing their charts
- **Overfitting:** tuning on the reported period, hidden number of trials, test periods too short
- **Benchmark and measurement:** no buy-and-hold comparison, wrong annualisation, nominal returns
  under high inflation

The report ends with a verdict: TRUSTWORTHY, NEEDS FIXES or NOT TRUSTWORTHY. Any critical finding
means NOT TRUSTWORTHY.

## Scripts

The agent runs these itself when the code and data are available. They also work on their own.

**`scripts/lookahead_check.py`** changes only the future prices after a series of cut-off dates
and checks whether any signal before the cut-off changes. If it does, the signal uses data it could
not have known.

```
python scripts/lookahead_check.py STRATEGY_FILE FUNCTION PRICES_CSV
python scripts/lookahead_check.py --self-test
```

`FUNCTION` takes a price DataFrame and returns signals. Exit code 0 = passed, 1 = lookahead found,
2 = could not run. The script imports and runs the given file, so use it only on code you trust.

**`scripts/execution_check.py`** recomputes a strategy from its daily positions with trades at the
same-bar close, the next-day close and the next-day open, each with no cost, the given cost and double
cost, and compares it with buy-and-hold.

```
python scripts/execution_check.py POSITIONS_CSV PRICES_CSV [--index INDEX_CSV] [--cost 0.0015]
```

## Install

The skill is the whole folder: `SKILL.md`, `references/` and `scripts/`. `tests/` and `examples/` are
not needed to use it.

- **Claude Code:** copy the folder to `~/.claude/skills/backtest-auditor/` (all projects) or to
  `.claude/skills/backtest-auditor/` inside one project.
- **Claude apps:** make a zip and upload it as a skill:
  `python package_skill.py` (the zip must contain the `backtest-auditor/` folder, not loose files)
- **Other agents:** put the folder wherever your agent loads `SKILL.md` skills from.

The scripts need Python 3.11+ with numpy and pandas.

Then ask, for example: "Can I trust this backtest?" with the code and data attached.

## Testing the skill

To test the agent rather than the scripts, give it only `examples/momentum_demo/` (not the answer
key), ask whether the backtest can be trusted, and score its report against
[`examples/ANSWER_KEY.md`](examples/ANSWER_KEY.md). The scoring rules are at the end of that file.

## Limitations

- It can only check what it is given. Without the data or the code, those parts are listed as not
  checked rather than guessed.
- `lookahead_check.py` needs the signal logic as a function of a price table. Lookahead through other
  inputs (fundamentals, a model trained elsewhere, labels in a separate file) is not caught by the
  script and depends on the agent reading the code.
- `execution_check.py` handles one instrument, daily data, positions between -1 and 1 and a cost
  proportional to the amount traded. It ignores dividends, borrowing costs for short positions,
  minimum commissions and market impact.
- The skill has one test example so far. An agent can still miss things; the report says what was
  and was not checked so a reader can tell.

## Development

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```

## License

MIT. See [LICENSE](LICENSE).
