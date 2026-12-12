"""Execution and cost check: how much of a backtest result survives realistic trading?

Takes the strategy's positions (or signals) and the instrument's prices, and computes the same strategy
three ways:

    same-bar close   trade at the close of the day the signal is computed (the usual mistake: that
                     close is only known after the market has closed)
    next-day close   trade at the next day's close
    next-day open    trade at the next day's open (the realistic default)

each with no costs, the given cost and twice the given cost, and compares with buy-and-hold of the same
instrument over the same days (and an index, if given).

Usage:
    python scripts/execution_check.py POSITIONS_CSV PRICES_CSV [--index INDEX_CSV]
        [--cost 0.0015] [--position-col position] [--date-col date]

    POSITIONS_CSV  date + target position decided at that day's close: 0/1 (long-only) or -1..1
    PRICES_CSV     date + open + close of the same instrument
    INDEX_CSV      date + close of a benchmark index (optional)
    --cost         cost per unit traded, one way: commission + taxes + slippage (default 0.15%)

Exit code 0 always when it runs; read the table and the notes. 2 = could not run.
"""
import argparse
import math
import sys

import numpy as np
import pandas as pd

TRADING_DAYS = 252


# ---------- returns under each execution assumption ----------

def same_bar_close(pos, open_, close, cost):
    """Position decided at close t earns close t-1 -> close t. Uses a price not known at decision time."""
    ret = close.pct_change().fillna(0)
    change = pos.diff().fillna(pos.iloc[0]).abs()
    return pos * ret - change * cost


def next_close(pos, open_, close, cost):
    held = pos.shift(1).fillna(0)
    ret = close.pct_change().fillna(0)
    change = held.diff().fillna(held.iloc[0]).abs()
    return held * ret - change * cost


def next_open(pos, open_, close, cost):
    """Decided at close t, traded at open t+1. Overnight return belongs to yesterday's position,
    intraday return to today's; cost is paid at the open, between the two."""
    held = pos.shift(1).fillna(0)
    prev = held.shift(1).fillna(0)
    overnight = (open_ / close.shift(1) - 1).fillna(0)
    intraday = close / open_ - 1
    change = (held - prev).abs()
    return (1 + prev * overnight) * (1 - change * cost) * (1 + held * intraday) - 1


METHODS = {"same-bar close": same_bar_close, "next-day close": next_close, "next-day open": next_open}


# ---------- metrics ----------

def metrics(ret):
    equity = (1 + ret).cumprod()
    years = (ret.index[-1] - ret.index[0]).days / 365.25
    total = equity.iloc[-1] - 1
    annual = (equity.iloc[-1]) ** (1 / years) - 1 if years > 0 and equity.iloc[-1] > 0 else float("nan")
    sd = ret.std(ddof=1)
    sharpe = ret.mean() / sd * math.sqrt(TRADING_DAYS) if sd > 1e-12 else None
    dd = float((equity / equity.cummax() - 1).min())
    return {"total": float(total), "annual": float(annual), "sharpe": sharpe, "max_dd": dd}


def run(positions, prices, cost=0.0015, index=None):
    """positions: Series (target position at each close). prices: DataFrame with open, close."""
    for c in ("open", "close"):
        if c not in prices.columns:
            raise ValueError(f"prices need an '{c}' column")
    common = positions.index.intersection(prices.index)
    if len(common) < 20:
        raise ValueError(f"need at least 20 common dates, got {len(common)}")
    pos = positions.loc[common].astype(float).clip(-1, 1)
    p = prices.loc[common]
    rows = []
    for name, fn in METHODS.items():
        for label, c in (("no cost", 0.0), ("cost", cost), ("2x cost", 2 * cost)):
            rows.append({"execution": name, "costs": label, **metrics(fn(pos, p["open"], p["close"], c))})
    table = pd.DataFrame(rows)
    # buy-and-hold over the same days, bought at the second day's open like the strategy could
    bh = next_open(pd.Series(1.0, index=common), p["open"], p["close"], cost)
    bench = {"buy-and-hold": metrics(bh)}
    if index is not None:
        ic = index.reindex(common).ffill()["close"]
        bench["index"] = metrics(ic.pct_change().fillna(0))
    trades = int((pos.diff().fillna(pos.iloc[0]) != 0).sum())
    return {"table": table, "bench": bench, "trades": trades, "exposure": float(pos.abs().mean()),
            "days": len(common), "cost": cost}


def _pct(x):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.1%}"


def notes(r):
    t = r["table"].set_index(["execution", "costs"])
    out = []
    naive = t.loc[("same-bar close", "no cost"), "annual"]
    real = t.loc[("next-day open", "cost"), "annual"]
    if not (math.isnan(naive) or math.isnan(real)):
        out.append(f"Same-bar close without costs: {_pct(naive)} a year. Next-day open with costs: {_pct(real)}. "
                   f"Difference: {(naive - real) * 100:+.1f} points a year.")
        if naive - real > 0.05:
            out.append("A large part of the naive result depends on trading at a price not yet known and/or on "
                       "ignoring costs. Report the next-day-open, with-cost line.")
    double = t.loc[("next-day open", "2x cost"), "annual"]
    bh = r["bench"]["buy-and-hold"]["annual"]
    if not math.isnan(double) and not math.isnan(bh):
        if real > bh and double <= bh:
            out.append("The edge over buy-and-hold disappears when costs double: it is fragile.")
    if not math.isnan(real) and not math.isnan(bh):
        verb = "beats" if real > bh else "does not beat"
        out.append(f"Realistic version {verb} buy-and-hold of the same instrument ({_pct(real)} vs {_pct(bh)} a year).")
    if r["trades"] / max(r["days"], 1) * TRADING_DAYS > 50:
        out.append(f"About {r['trades'] / r['days'] * TRADING_DAYS:.0f} position changes a year: results are very "
                   "sensitive to the cost assumption.")
    return out


def render(r):
    lines = [f"{r['days']} days, {r['trades']} position changes, exposure {r['exposure']:.0%}, "
             f"cost {r['cost']:.3%} per unit traded (one way)", "",
             f"{'Execution':<16}{'Costs':<9}{'Annual':>9}{'Total':>10}{'Sharpe':>8}{'MaxDD':>8}"]
    for _, x in r["table"].iterrows():
        sh = "-" if x["sharpe"] is None or (isinstance(x["sharpe"], float) and math.isnan(x["sharpe"])) else f"{x['sharpe']:.2f}"
        lines.append(f"{x['execution']:<16}{x['costs']:<9}{_pct(x['annual']):>9}{_pct(x['total']):>10}{sh:>8}{x['max_dd']:>8.0%}")
    lines.append("")
    for name, m in r["bench"].items():
        sh = "-" if m["sharpe"] is None else f"{m['sharpe']:.2f}"
        lines.append(f"{name:<25}{_pct(m['annual']):>9}{_pct(m['total']):>10}{sh:>8}{m['max_dd']:>8.0%}")
    lines.append("")
    lines += [f"- {n}" for n in notes(r)]
    return "\n".join(lines)


def _read(path, date_col):
    df = pd.read_csv(path)
    col = date_col or next((c for c in df.columns if c.lower() in ("date", "datetime", "time", "tarih")), None)
    if col is None:
        raise ValueError(f"{path}: no date column found; pass --date-col")
    df[col] = pd.to_datetime(df[col])
    df = df.set_index(col).sort_index()
    df.columns = [c.lower() for c in df.columns]
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("positions_csv")
    ap.add_argument("prices_csv")
    ap.add_argument("--index")
    ap.add_argument("--cost", type=float, default=0.0015)
    ap.add_argument("--position-col", default=None)
    ap.add_argument("--date-col", default=None)
    a = ap.parse_args(argv)
    try:
        pos_df = _read(a.positions_csv, a.date_col)
        col = (a.position_col or "").lower() or next(
            (c for c in pos_df.columns if c in ("position", "signal", "pos", "pozisyon", "sinyal")), pos_df.columns[0])
        prices = _read(a.prices_csv, a.date_col)
        index = _read(a.index, a.date_col) if a.index else None
        if not 0 <= a.cost < 0.1:
            raise ValueError(f"--cost looks wrong: {a.cost} (0.0015 means 0.15%)")
        result = run(pos_df[col], prices, a.cost, index)
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        return 2
    print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
