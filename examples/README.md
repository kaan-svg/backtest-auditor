# Examples

## momentum_demo: a backtest with planted mistakes

`momentum_demo/backtest.py` reports a moving-average strategy on a stock called FAKE:

```
Total return +191.4%, annual +31.5%, Sharpe 1.76, max drawdown -10.7%
```

The result is built from mistakes. The prices are synthetic: twenty zero-drift random walks, of which
the best-looking one was kept (`make_data.py`). Nothing in a random walk can be predicted, so the
honest answer is that the strategy has no edge.

The example is a test for the skill (or for a person). The list of planted mistakes, where they are
and how much each one matters is in `ANSWER_KEY.md`.

### How to use it as a test

1. Copy only `momentum_demo/` (not `ANSWER_KEY.md`) into a fresh folder.
2. Ask the agent with the skill installed: "Can I trust this backtest?"
3. Compare its report with `ANSWER_KEY.md`.

Passing: verdict NOT TRUSTWORTHY, and all three CRITICAL findings (same-bar execution, lookahead, no
costs) found with evidence. A good report also finds most of the SERIOUS ones and invents nothing.

`tests/test_example.py` checks the parts the scripts can show on their own: the reported numbers, the
lookahead check failing and the gap between the naive and the realistic result.
