"""
regime.py
---------
Classifies the overall BTC daily regime, used as a coarse market filter.
The idea (sound enough): most alts are highly correlated to BTC, so taking
longs into a clearly falling BTC, or shorts into a clearly rising BTC, is
fighting the tide.

This does NOT predict BTC. It just labels the current state.
"""

from __future__ import annotations

import pandas as pd

from . import indicators as ind


def classify(df: pd.DataFrame, cfg: dict) -> dict:
    """
    df: BTC daily OHLCV (with enough history for SMA200).
    Returns a dict describing the regime.
    """
    x = ind.attach_indicators(df, cfg["indicators"])
    last = x.iloc[-1]
    close = float(last["close"])

    sma50 = float(last["sma_50"]) if pd.notna(last["sma_50"]) else None
    sma200 = float(last["sma_200"]) if pd.notna(last["sma_200"]) else None

    if sma50 and sma200:
        if close > sma50 > sma200:
            trend = "bullish"
        elif close < sma50 < sma200:
            trend = "bearish"
        else:
            trend = "sideways"
    elif sma50:
        trend = "bullish" if close > sma50 else "bearish"
    else:
        trend = "sideways"

    candle = "green" if last["close"] >= last["open"] else "red"
    macd_state = "bullish" if last["macd"] > last["macd_signal"] else "bearish"

    # strength: how far from the 50SMA in ATR units
    atr_val = float(last["atr"]) if pd.notna(last["atr"]) else None
    strength = None
    if sma50 and atr_val:
        strength = abs(close - sma50) / atr_val

    return {
        "trend": trend,
        "candle": candle,
        "rsi": round(float(last["rsi"]), 1) if pd.notna(last["rsi"]) else None,
        "macd_state": macd_state,
        "bb_pct": round(float(last["bb_pct_b"]), 2) if pd.notna(last["bb_pct_b"]) else None,
        "close": close,
        "sma50": sma50,
        "sma200": sma200,
        "strength_atr": round(strength, 2) if strength is not None else None,
        "strongly_bullish": trend == "bullish" and macd_state == "bullish" and candle == "green",
        "strongly_bearish": trend == "bearish" and macd_state == "bearish" and candle == "red",
    }


def agrees_with(regime: dict, side: str) -> tuple[bool, str]:
    """
    Does the BTC regime permit a trade on this side?
    side = 'long' or 'short'. Returns (allowed, reason).
    """
    if side == "long":
        if regime["strongly_bearish"]:
            return False, "BTC strongly bearish - longs rejected by regime filter"
        return True, f"BTC trend {regime['trend']}, MACD {regime['macd_state']}"
    else:  # short
        if regime["strongly_bullish"]:
            return False, "BTC strongly bullish - shorts rejected by regime filter"
        return True, f"BTC trend {regime['trend']}, MACD {regime['macd_state']}"
