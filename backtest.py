"""
backtest.py
-----------
A deliberately simple, deliberately honest walk-forward backtest.

Why it is built this way
------------------------
The single most common way these scanners fool their builder is an
over-tuned backtest: you nudge thresholds until the equity curve looks
beautiful, then it dies live. This module fights that in three ways:

  1. It charges realistic costs every trade (taker fees + funding + slippage),
     because gross results are fantasy.
  2. It reports expectancy and trade count, not just a pretty curve, so you can
     see whether an "edge" is real or just a handful of lucky trades.
  3. It refuses to optimize anything for you. There is no parameter-fitting
     loop. If you want to test a threshold, you set it and run once.

Treat a good-looking result with deep suspicion. A strategy needs to survive
out-of-sample, across regimes, with costs, on data it was never tuned on,
before it means anything. Most retail technical strategies do not.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import indicators as ind
from . import scoring
from .regime import classify

log = logging.getLogger("scanner.backtest")


def run(
    candles: pd.DataFrame,
    btc_candles: pd.DataFrame,
    cfg: dict,
    side: str = "long",
    warmup: int = 210,
) -> dict:
    """
    Walk forward day by day. On each closed candle, score the setup; if it
    clears the selection threshold, simulate a trade with the trade_plan
    levels, then check the following candles for TP1 / SL.
    """
    from .trade_plan import build as build_plan

    thr = cfg["selection"]["min_score"]
    fee = cfg["backtest"]["taker_fee_pct"] / 100
    funding = cfg["backtest"]["daily_funding_pct"] / 100
    slippage = cfg["backtest"]["slippage_pct"] / 100
    max_hold = cfg["backtest"]["max_hold_days"]

    trades = []
    i = warmup
    n = len(candles)
    while i < n - 1:
        hist = candles.iloc[: i + 1]
        # align BTC history to same date
        btc_hist = btc_candles[btc_candles.index <= hist.index[-1]]
        if len(btc_hist) < warmup:
            i += 1
            continue
        regime = classify(btc_hist, cfg)
        setup = scoring.score_setup(hist, side, regime, cfg)
        if setup is None or setup["score"] < thr:
            i += 1
            continue

        plan = build_plan(setup, cfg["trade_plan"])
        entry = plan["entry"] * (1 + slippage if side == "long" else 1 - slippage)
        stop, tp1 = plan["stop"], plan["tp1"]

        outcome, exit_price, held = None, None, 0
        for j in range(i + 1, min(i + 1 + max_hold, n)):
            bar = candles.iloc[j]
            held = j - i
            if side == "long":
                if bar["low"] <= stop:
                    outcome, exit_price = "loss", stop
                    break
                if bar["high"] >= tp1:
                    outcome, exit_price = "win", tp1
                    break
            else:
                if bar["high"] >= stop:
                    outcome, exit_price = "loss", stop
                    break
                if bar["low"] <= tp1:
                    outcome, exit_price = "win", tp1
                    break
        if outcome is None:  # timed out -> exit at close
            exit_price = float(candles.iloc[min(i + max_hold, n - 1)]["close"])
            held = max_hold
            outcome = "timeout"

        gross = ((exit_price - entry) / entry) if side == "long" else ((entry - exit_price) / entry)
        costs = 2 * fee + slippage + funding * held
        net = gross - costs
        trades.append({"date": hist.index[-1], "outcome": outcome,
                       "gross_pct": gross * 100, "net_pct": net * 100, "held": held})
        i += held + 1  # no overlapping trades

    if not trades:
        return {"trades": 0, "note": "No setups cleared the threshold in this window."}

    tdf = pd.DataFrame(trades)
    wins = (tdf["net_pct"] > 0).sum()
    expectancy = tdf["net_pct"].mean()
    return {
        "side": side,
        "trades": len(tdf),
        "win_rate_pct": round(wins / len(tdf) * 100, 1),
        "avg_net_pct_per_trade": round(expectancy, 3),
        "median_net_pct": round(float(tdf["net_pct"].median()), 3),
        "best_pct": round(float(tdf["net_pct"].max()), 2),
        "worst_pct": round(float(tdf["net_pct"].min()), 2),
        "total_net_pct_naive_sum": round(float(tdf["net_pct"].sum()), 2),
        "avg_hold_days": round(float(tdf["held"].mean()), 1),
        "WARNING": (
            "Costs are modeled but assumptions are optimistic. Few trades = "
            "noise. A positive number here is NOT evidence of a live edge."
        ),
    }
