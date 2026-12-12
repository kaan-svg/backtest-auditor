"""Lookahead check for a signal function.

Changes prices after a cut-off date and recomputes the signals. A signal for day t must not depend on
anything after day t, so every signal on or before the cut-off must stay exactly the same. The future is
changed at several cut-offs, once sharply down (x0.3) and once sharply up (x3): a single small random
change can miss a strategy that peeks at the next bar.

Usage:
    python scripts/lookahead_check.py STRATEGY_FILE FUNCTION PRICES_CSV [--date-col date] [--cutoffs 8]

    STRATEGY_FILE  Python file that defines the signal function
    FUNCTION       name of a function: f(prices: DataFrame) -> Series or DataFrame indexed like prices
    PRICES_CSV     price data with a date column; every numeric column is treated as data to perturb

    python scripts/lookahead_check.py --self-test     # proves the check catches known cheats

Exit code 0 = PASS, 1 = FAIL (lookahead found), 2 = could not run.
This imports and runs the given file: only use it on code you trust.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FACTORS = (0.3, 3.0)


def _as_frame(x, index):
    if isinstance(x, pd.Series):
        x = x.to_frame()
    if not isinstance(x, pd.DataFrame):
        raise TypeError(f"signal function must return a Series or DataFrame, got {type(x).__name__}")
    if not x.index.equals(index):
        raise ValueError("signal index does not match the price index; return one value per input row")
    return x


def check(signal_fn, prices, cutoffs=8, warmup=0.25, atol=1e-9):
    """Return a dict: passed, failures (list of dicts), cutoffs tested."""
    numeric = prices.select_dtypes("number").columns
    if len(numeric) == 0:
        raise ValueError("prices have no numeric columns to perturb")
    n = len(prices)
    if n < 20:
        raise ValueError(f"need at least 20 rows, got {n}")
    base = _as_frame(signal_fn(prices.copy()), prices.index)
    start = max(int(n * warmup), 1)
    points = sorted(set(np.linspace(start, n - 2, cutoffs).astype(int)))
    failures = []
    for cut in points:
        for factor in FACTORS:
            changed = prices.copy()
            changed.iloc[cut + 1:, [prices.columns.get_loc(c) for c in numeric]] *= factor
            new = _as_frame(signal_fn(changed), prices.index)
            past_old, past_new = base.iloc[:cut + 1], new.iloc[:cut + 1]
            diff = ~np.isclose(past_old.to_numpy(dtype=float), past_new.to_numpy(dtype=float),
                               atol=atol, equal_nan=True)
            if diff.any():
                rows = np.where(diff.any(axis=1))[0]
                failures.append({"cutoff": prices.index[cut], "factor": factor, "changed_rows": len(rows),
                                 "first_changed": prices.index[rows[0]], "last_changed": prices.index[rows[-1]]})
    return {"passed": not failures, "failures": failures, "cutoffs": [prices.index[p] for p in points]}


def _d(t):
    """2020-05-20 00:00:00 -> 2020-05-20 (keeps the time for intraday data)."""
    t = pd.Timestamp(t)
    return str(t.date()) if t == t.normalize() else str(t)


def report(result):
    if result["passed"]:
        return (f"PASS: signals up to each of {len(result['cutoffs'])} cut-offs did not change when later "
                f"prices were multiplied by {' and '.join(map(str, FACTORS))}.")
    f = result["failures"]
    lines = [f"FAIL: lookahead. Past signals changed when only future prices changed "
             f"({len(f)} of {2 * len(result['cutoffs'])} perturbations)."]
    for x in f[:5]:
        lines.append(f"  cut-off {_d(x['cutoff'])}, future x{x['factor']}: {x['changed_rows']} past rows changed "
                     f"({_d(x['first_changed'])} .. {_d(x['last_changed'])})")
    nearest = [x for x in f if x["last_changed"] == x["cutoff"] and x["changed_rows"] <= 2]
    if nearest and len(nearest) == len(f):
        lines.append("  Only the rows right before each cut-off change: typical of shift(-1) or a "
                     "next-bar value used in the signal.")
    elif max(x["changed_rows"] for x in f) > 5:
        lines.append("  Many past rows change: typical of a statistic over the whole series "
                     "(mean, std, max, scaling, a fitted model) or backward filling.")
    return "\n".join(lines)


def load_function(path, name):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, name):
        raise AttributeError(f"{path} has no function {name!r}")
    return getattr(module, name)


def load_prices(path, date_col=None):
    df = pd.read_csv(path)
    col = date_col or next((c for c in df.columns if c.lower() in ("date", "datetime", "time", "tarih")), None)
    if col is None:
        raise ValueError("no date column found; pass --date-col")
    df[col] = pd.to_datetime(df[col])
    return df.set_index(col).sort_index()


# ---------- self-test: the check must catch these ----------

def _clean_ma(p):
    c = p["close"]
    return (c.rolling(5).mean() > c.rolling(20).mean()).astype(int)


CHEATS = {
    "next bar (shift(-1))": lambda p: (p["close"].shift(-1) > p["close"]).astype(int),
    "whole-series mean": lambda p: (p["close"] > p["close"].mean()).astype(int),
    "centered rolling window": lambda p: (p["close"] > p["close"].rolling(11, center=True).mean()).astype(int),
    "backward fill": lambda p: (p["close"].where(p.index.day_of_week == 4).bfill() > p["close"]).astype(int),
    "min-max scaling on all data": lambda p: ((p["close"] - p["close"].min())
                                              / (p["close"].max() - p["close"].min()) > 0.5).astype(int),
}


def self_test(seed=0):
    r = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(r.normal(0, 0.02, 400)))
    prices = pd.DataFrame({"close": close}, index=pd.bdate_range("2020-01-01", periods=400))
    ok = check(_clean_ma, prices)["passed"]
    lines = [f"{'clean moving average':<30} {'PASS (expected PASS)' if ok else 'FAIL (expected PASS)'}"]
    all_ok = ok
    for name, fn in CHEATS.items():
        caught = not check(fn, prices)["passed"]
        all_ok &= caught
        lines.append(f"{name:<30} {'caught' if caught else 'MISSED'}")
    return all_ok, "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("strategy_file", nargs="?")
    ap.add_argument("function", nargs="?")
    ap.add_argument("prices_csv", nargs="?")
    ap.add_argument("--date-col")
    ap.add_argument("--cutoffs", type=int, default=8)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        ok, text = self_test()
        print(text)
        return 0 if ok else 1
    if not (a.strategy_file and a.function and a.prices_csv):
        ap.print_usage()
        return 2
    try:
        fn = load_function(a.strategy_file, a.function)
        prices = load_prices(a.prices_csv, a.date_col)
        result = check(fn, prices, cutoffs=a.cutoffs)
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        return 2
    print(report(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
