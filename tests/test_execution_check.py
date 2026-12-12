import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ec", ROOT / "scripts" / "execution_check.py")
ec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)


def frame(open_, close):
    idx = pd.bdate_range("2024-01-01", periods=len(close))
    return pd.DataFrame({"open": open_, "close": close}, index=idx, dtype=float)


def test_hand_example_next_open():
    """open 100 102 110 108 100 / close 101 105 106 104 99, position 1 1 0 0 0 (decided at close).
    Next-day open: buy at open of day 1 (102), sell at open of day 3 (108)."""
    p = frame([100, 102, 110, 108, 100], [101, 105, 106, 104, 99])
    pos = pd.Series([1, 1, 0, 0, 0], index=p.index, dtype=float)
    r = ec.next_open(pos, p["open"], p["close"], 0.0)
    assert (1 + r).prod() == pytest.approx(108 / 102)
    r = ec.next_open(pos, p["open"], p["close"], 0.01)
    assert (1 + r).prod() == pytest.approx(0.99 * 108 / 102 * 0.99)


def test_hand_example_same_bar_and_next_close():
    p = frame([100, 102, 110, 108, 100], [101, 105, 106, 104, 99])
    pos = pd.Series([1, 1, 0, 0, 0], index=p.index, dtype=float)
    # same-bar: earns close day0->day1 (pos day1) and nothing else -> 105/101; day 0 has no return
    assert (1 + ec.same_bar_close(pos, p["open"], p["close"], 0.0)).prod() == pytest.approx(105 / 101)
    # next close: held day1, day2 -> 105/101 * 106/105
    assert (1 + ec.next_close(pos, p["open"], p["close"], 0.0)).prod() == pytest.approx(106 / 101)


def rand_prices(n=600, seed=0):
    r = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(r.normal(0.0004, 0.02, n)))
    o = c * np.exp(r.normal(0, 0.008, n))
    return frame(o, c)


def test_cheating_signal_looks_great_only_same_bar():
    """A signal equal to 'tomorrow's close is higher' is perfect at same-bar close only if it peeks;
    here we use 'today's close is higher than yesterday's' (known only at today's close): same-bar
    execution captures the move that created the signal."""
    p = rand_prices()
    pos = (p["close"].pct_change() > 0).astype(float)
    r = ec.run(pos, p, cost=0.0)
    t = r["table"].set_index(["execution", "costs"])
    assert t.loc[("same-bar close", "no cost"), "annual"] > 1.0          # absurdly good
    assert t.loc[("next-day open", "no cost"), "annual"] < 0.3            # the edge is gone
    assert any("price not yet known" in n for n in ec.notes(r))


def test_costs_are_monotonic():
    p = rand_prices()
    pos = (p["close"] > p["close"].rolling(10).mean()).astype(float)
    t = ec.run(pos, p, cost=0.002)["table"].set_index(["execution", "costs"])
    for m in ec.METHODS:
        assert t.loc[(m, "no cost"), "annual"] > t.loc[(m, "cost"), "annual"] > t.loc[(m, "2x cost"), "annual"]


def test_always_long_matches_buy_and_hold():
    p = rand_prices()
    r = ec.run(pd.Series(1.0, index=p.index), p, cost=0.0015)
    t = r["table"].set_index(["execution", "costs"])
    assert t.loc[("next-day open", "cost"), "annual"] == pytest.approx(r["bench"]["buy-and-hold"]["annual"])


def test_short_positions():
    p = frame([100, 100, 100], [100, 90, 81])
    pos = pd.Series([-1, -1, -1], index=p.index, dtype=float)
    r = ec.next_close(pos, p["open"], p["close"], 0.0)
    assert (1 + r).prod() == pytest.approx(1.1 * 1.1)   # short from day 0 close: 100 -> 90 -> 81, +10% twice


def test_render_and_index():
    p = rand_prices()
    idx = p[["close"]] * 1.0
    r = ec.run((p["close"] > p["close"].rolling(20).mean()).astype(float), p, index=idx)
    text = ec.render(r)
    assert "next-day open" in text and "buy-and-hold" in text and "index" in text


def test_bad_inputs():
    p = rand_prices(30)
    with pytest.raises(ValueError, match="open"):
        ec.run(pd.Series(1.0, index=p.index), p[["close"]])
    with pytest.raises(ValueError, match="20 common"):
        ec.run(pd.Series(1.0, index=p.index[:10]), p)


def test_cli(tmp_path, capsys):
    p = rand_prices()
    p.reset_index(names="date").to_csv(tmp_path / "prices.csv", index=False)
    pos = (p["close"] > p["close"].rolling(20).mean()).astype(int).rename("signal")
    pos.rename_axis("date").reset_index().to_csv(tmp_path / "pos.csv", index=False)
    assert ec.main([str(tmp_path / "pos.csv"), str(tmp_path / "prices.csv")]) == 0
    assert "Execution" in capsys.readouterr().out
    assert ec.main([str(tmp_path / "pos.csv"), str(tmp_path / "prices.csv"), "--cost", "0.5"]) == 2
