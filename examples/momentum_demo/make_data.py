"""Generates prices.csv: synthetic prices for "FAKE".

Twenty stocks are simulated as pure random walks with zero drift, and the one with the best total
return is kept, the way a stock gets "picked from the watchlist because its chart looked good". There
is nothing to predict in a random walk, so any strategy's true edge on this data is zero. Kept in the
repo so the data can be regenerated and checked; the backtest itself only reads prices.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def one_stock(rng, start, end):
    days = pd.bdate_range(start, end)
    n = len(days)
    log_ret = rng.normal(0.0, 0.018, n)
    gap = rng.normal(0.0, 0.006, n)                    # part of each day's move happens overnight
    close = 50 * np.exp(np.cumsum(log_ret))
    open_ = np.r_[50.0, close[:-1]] * np.exp(gap)
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.006, n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.006, n)))
    volume = rng.lognormal(13, 0.4, n).round()
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=days)
    # holidays: the exchange is closed but the data source still has a row repeating the last close
    holidays = df.index[rng.choice(n, 40, replace=False)]
    for d in holidays:
        i = df.index.get_loc(d)
        if i > 0:
            last = df["close"].iloc[i - 1]
            df.loc[d, ["open", "high", "low", "close", "volume"]] = [last, last, last, last, 0]
    df.index.name = "date"
    return df.round(4)


def make(seed=7, stocks=20, start="2020-01-01", end="2024-12-31"):
    rng = np.random.default_rng(seed)
    candidates = [one_stock(rng, start, end) for _ in range(stocks)]
    return max(candidates, key=lambda df: df["close"].iloc[-1] / df["close"].iloc[0])


if __name__ == "__main__":
    make().to_csv(HERE / "prices.csv")
    print("wrote", HERE / "prices.csv")
