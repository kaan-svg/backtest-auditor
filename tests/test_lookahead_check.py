import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("lc", ROOT / "scripts" / "lookahead_check.py")
lc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lc)


def prices(n=400, seed=1):
    r = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(r.normal(0, 0.02, n)))
    return pd.DataFrame({"open": c * 0.99, "close": c, "volume": 1000.0}, index=pd.bdate_range("2020-01-01", periods=n))


def test_clean_strategy_passes():
    assert lc.check(lc._clean_ma, prices())["passed"]


@pytest.mark.parametrize("name", list(lc.CHEATS))
def test_every_cheat_is_caught(name):
    assert not lc.check(lc.CHEATS[name], prices())["passed"]


@pytest.mark.parametrize("seed", range(5))
def test_next_bar_cheat_caught_on_any_data(seed):
    """The weakness found in bist-backtest: a single random perturbation could miss shift(-1)."""
    assert not lc.check(lc.CHEATS["next bar (shift(-1))"], prices(seed=seed))["passed"]


def test_dataframe_output_and_multiple_columns():
    def two(p):
        return pd.DataFrame({"a": p["close"].rolling(3).mean(), "b": p["open"].shift(1)})
    assert lc.check(two, prices())["passed"]


def test_report_hints():
    nxt = lc.report(lc.check(lc.CHEATS["next bar (shift(-1))"], prices()))
    assert nxt.startswith("FAIL") and "shift(-1)" in nxt
    whole = lc.report(lc.check(lc.CHEATS["whole-series mean"], prices()))
    assert "whole series" in whole
    assert lc.report(lc.check(lc._clean_ma, prices())).startswith("PASS")


def test_bad_inputs():
    with pytest.raises(ValueError, match="index"):
        lc.check(lambda p: p["close"].iloc[:-1], prices())
    with pytest.raises(TypeError):
        lc.check(lambda p: 1, prices())
    with pytest.raises(ValueError, match="20 rows"):
        lc.check(lc._clean_ma, prices(10))


def test_cli_end_to_end(tmp_path, capsys):
    p = prices().reset_index(names="date")
    p.to_csv(tmp_path / "prices.csv", index=False)
    (tmp_path / "strat.py").write_text(
        "def good(p):\n    return (p['close'] > p['close'].rolling(10).mean()).astype(int)\n"
        "def bad(p):\n    return (p['close'].shift(-1) > p['close']).astype(int)\n")
    assert lc.main([str(tmp_path / "strat.py"), "good", str(tmp_path / "prices.csv")]) == 0
    assert lc.main([str(tmp_path / "strat.py"), "bad", str(tmp_path / "prices.csv")]) == 1
    assert lc.main([str(tmp_path / "strat.py"), "missing", str(tmp_path / "prices.csv")]) == 2
    assert "FAIL" in capsys.readouterr().out


def test_self_test_passes():
    ok, text = lc.self_test()
    assert ok and "MISSED" not in text
