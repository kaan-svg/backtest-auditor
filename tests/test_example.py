"""The example backtest reports what the README says, and the scripts expose it."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "momentum_demo"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bt = load("demo_backtest", DEMO / "backtest.py")
md = load("demo_data", DEMO / "make_data.py")
lc = load("lc", ROOT / "scripts" / "lookahead_check.py")
ec = load("ec", ROOT / "scripts" / "execution_check.py")


@pytest.fixture(scope="module")
def prices():
    return bt.load_prices()


def test_data_regenerates_exactly(prices):
    fresh = md.make()
    pd.testing.assert_frame_equal(fresh, prices, check_freq=False, check_exact=False, rtol=1e-6)


def test_reported_numbers(prices):
    best = bt.grid(prices).iloc[0]
    assert (best.fast, best.slow) == (2, 20)
    assert best.total == pytest.approx(1.914, abs=0.001)
    assert best.sharpe == pytest.approx(1.76, abs=0.01)


def test_lookahead_check_fails(prices):
    assert not lc.check(bt.signal, prices)["passed"]


def test_realistic_result_is_a_loss(prices):
    r = ec.run(bt.signal(prices), prices, cost=0.0021)
    t = r["table"].set_index(["execution", "costs"])
    assert t.loc[("same-bar close", "no cost"), "total"] == pytest.approx(1.914, abs=0.001)
    assert t.loc[("next-day open", "cost"), "total"] < 0
    assert r["bench"]["buy-and-hold"]["total"] > 3


def test_filler_rows_present(prices):
    assert (prices["volume"] == 0).sum() == 40
