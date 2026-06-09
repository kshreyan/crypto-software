"""
pipeline.py
-----------
Orchestrates one daily scan:
  1. classify BTC regime
  2. pull the liquid universe
  3. score every coin long & short
  4. rank, shortlist, build trade plans
  5. hand results to the report layer
"""

from __future__ import annotations

import logging

import pandas as pd

from . import scoring
from .data.binance import BinanceFutures
from .regime import classify
from .trade_plan import build as build_plan

log = logging.getLogger("scanner.pipeline")


def _provider(cfg: dict):
    # Single provider for now; swap here when you add Bybit etc.
    return BinanceFutures(cfg["data"])


def run_scan(cfg: dict) -> dict:
    provider = _provider(cfg)
    analyze_closed_only = cfg["data"].get("analyze_closed_candles_only", True)

    log.info("Fetching BTC for regime filter...")
    btc = provider.daily_candles("BTCUSDT", cfg["data"]["candle_history"])
    if analyze_closed_only:
        btc = btc.iloc[:-1]  # drop today's still-forming candle
    regime = classify(btc, cfg)
    log.info("BTC regime: %s | candle %s | MACD %s",
             regime["trend"], regime["candle"], regime["macd_state"])

    log.info("Building liquid universe (top %d)...", cfg["universe"]["top_n"])
    universe = provider.liquid_universe(
        cfg["universe"]["top_n"], cfg["universe"]["min_age_days"]
    )
    log.info("Universe size: %d symbols", len(universe))

    long_setups, short_setups = [], []
    for row in universe:
        sym = row["symbol"]
        if sym == "BTCUSDT":
            continue
        try:
            df = provider.daily_candles(sym, cfg["data"]["candle_history"])
            if analyze_closed_only:
                df = df.iloc[:-1]
            if len(df) < cfg["data"]["min_candles"]:
                continue
            for side, bucket in (("long", long_setups), ("short", short_setups)):
                setup = scoring.score_setup(df, side, regime, cfg)
                if setup is None:
                    continue
                bucket.append({"symbol": sym, "setup": setup})
        except Exception as e:  # never let one bad symbol kill the run
            log.warning("Skipping %s: %s", sym, e)
            continue

    top_n = cfg["selection"]["shortlist_per_side"]
    long_setups.sort(key=lambda x: x["setup"]["score"], reverse=True)
    short_setups.sort(key=lambda x: x["setup"]["score"], reverse=True)
    longs = long_setups[:top_n]
    shorts = short_setups[:top_n]

    for it in longs + shorts:
        it["plan"] = build_plan(it["setup"], cfg["trade_plan"])

    thr = cfg["selection"]["min_score"]
    best_long = longs[0] if longs and longs[0]["setup"]["score"] >= thr else None
    best_short = shorts[0] if shorts and shorts[0]["setup"]["score"] >= thr else None

    return {
        "regime": regime,
        "longs": longs,
        "shorts": shorts,
        "final": {"long": best_long, "short": best_short},
        "universe_size": len(universe),
    }
