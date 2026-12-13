"""Moving-average momentum strategy for FAKE.

FAKE was picked from our 20-stock watchlist because its chart showed the clearest trends. The
strategy is long when the fast moving average is above the slow one and volume is above average,
otherwise in cash. We searched the parameter grid and report the best combination.

Run:  python backtest.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load_prices(path=HERE / "prices.csv"):
    df = pd.read_csv(path, parse_dates=["date"], index_col="date")
    return df.sort_index()


def signal(prices, fast=2, slow=20):
    close = prices["close"]
    fast_ma = close.rolling(fast).mean().bfill()
    slow_ma = close.rolling(slow).mean().bfill()
    busy = prices["volume"] > prices["volume"].mean()
    return ((fast_ma > slow_ma) & busy).astype(int)


def backtest(prices, fast, slow):
    pos = signal(prices, fast, slow)
    daily = pos * prices["close"].pct_change().fillna(0)
    equity = (1 + daily).cumprod()
    annual = daily.mean() * 365
    sharpe = daily.mean() / daily.std() * np.sqrt(365)
    drawdown = (equity / equity.cummax() - 1).min()
    return {"fast": fast, "slow": slow, "total": equity.iloc[-1] - 1, "annual": annual,
            "sharpe": sharpe, "max_dd": drawdown}


def grid(prices):
    rows = [backtest(prices, f, s) for f in range(2, 21) for s in range(20, 101, 5) if f < s]
    return pd.DataFrame(rows).sort_values("sharpe", ascending=False)


if __name__ == "__main__":
    prices = load_prices()
    best = grid(prices).iloc[0]
    print(f"FAKE momentum, {prices.index[0].date()} to {prices.index[-1].date()}")
    print(f"Best parameters: fast={best.fast:.0f}, slow={best.slow:.0f}")
    print(f"Total return {best.total:+.1%}, annual {best.annual:+.1%}, "
          f"Sharpe {best.sharpe:.2f}, max drawdown {best.max_dd:.1%}")
