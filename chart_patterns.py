"""
chart_patterns.py
-----------------
Approximate detection of the chart patterns in the original spec: double/
triple tops & bottoms, bull/bear flags, ascending/descending triangles, and
range breakouts/breakdowns.

Strong honest note: chart-pattern detection on price is notoriously subjective
and prone to false positives. These detectors are deliberately conservative and
geometric. A match means "the recent structure loosely resembles X", not "X is
confirmed and will resolve in the textbook direction." Use it as one weak input.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .support_resistance import swing_points


def _pct(a, b):
    return abs(a - b) / b if b else np.inf


def double_triple(df: pd.DataFrame, lookback: int, tol: float) -> dict | None:
    """Detect double/triple tops and bottoms from recent swing pivots."""
    window = df.iloc[-lookback:]
    highs, lows = swing_points(window, 2, 2)
    price = float(df["close"].iloc[-1])

    # Tops: two/three swing highs at similar level => bearish if price below
    h_prices = [p for _, p in highs][-3:]
    if len(h_prices) >= 2 and all(_pct(h_prices[-1], p) <= tol for p in h_prices[-2:]):
        name = "Triple Top" if len(h_prices) >= 3 and all(
            _pct(h_prices[-1], p) <= tol for p in h_prices[-3:]) else "Double Top"
        strength = 65 if "Double" in name else 72
        return {"name": name, "direction": "bearish", "strength": strength}

    l_prices = [p for _, p in lows][-3:]
    if len(l_prices) >= 2 and all(_pct(l_prices[-1], p) <= tol for p in l_prices[-2:]):
        name = "Triple Bottom" if len(l_prices) >= 3 and all(
            _pct(l_prices[-1], p) <= tol for p in l_prices[-3:]) else "Double Bottom"
        strength = 65 if "Double" in name else 72
        return {"name": name, "direction": "bullish", "strength": strength}
    return None


def flag(df: pd.DataFrame, pole_len: int = 10, flag_len: int = 7) -> dict | None:
    """
    Bull/bear flag: a sharp move (pole) followed by a shallow counter-trend
    consolidation (flag).
    """
    if len(df) < pole_len + flag_len + 1:
        return None
    close = df["close"]
    pole_start = close.iloc[-(pole_len + flag_len)]
    pole_end = close.iloc[-flag_len]
    pole_ret = (pole_end - pole_start) / pole_start
    flag_slice = close.iloc[-flag_len:]
    flag_ret = (flag_slice.iloc[-1] - flag_slice.iloc[0]) / flag_slice.iloc[0]

    # bull flag: strong up pole, mild pullback
    if pole_ret > 0.12 and -0.06 < flag_ret < 0.02:
        return {"name": "Bull Flag", "direction": "bullish", "strength": 68}
    if pole_ret < -0.12 and -0.02 < flag_ret < 0.06:
        return {"name": "Bear Flag", "direction": "bearish", "strength": 68}
    return None


def triangle(df: pd.DataFrame, lookback: int = 30) -> dict | None:
    """
    Ascending triangle (flat highs, rising lows -> bullish) /
    descending triangle (flat lows, falling highs -> bearish), via linear fit
    on recent swing highs and lows.
    """
    window = df.iloc[-lookback:]
    highs, lows = swing_points(window, 2, 2)
    if len(highs) < 2 or len(lows) < 2:
        return None

    def slope(points):
        xs = np.arange(len(points))
        ys = np.array([p for _, p in points])
        if len(xs) < 2:
            return 0.0
        return float(np.polyfit(xs, ys, 1)[0]) / (ys.mean() or 1)

    hs = slope(highs)
    ls = slope(lows)
    flat = 0.002  # near-zero normalized slope threshold
    if abs(hs) < flat and ls > flat:
        return {"name": "Ascending Triangle", "direction": "bullish", "strength": 60}
    if abs(ls) < flat and hs < -flat:
        return {"name": "Descending Triangle", "direction": "bearish", "strength": 60}
    return None


def range_break(df: pd.DataFrame, lookback: int = 20) -> dict | None:
    """Range breakout/breakdown vs the prior N-day high/low."""
    if len(df) < lookback + 1:
        return None
    prior = df.iloc[-(lookback + 1):-1]
    hi = prior["high"].max()
    lo = prior["low"].min()
    close = float(df["close"].iloc[-1])
    if close > hi:
        return {"name": "Range Breakout", "direction": "bullish", "strength": 64}
    if close < lo:
        return {"name": "Range Breakdown", "direction": "bearish", "strength": 64}
    return None


def detect(df: pd.DataFrame, cfg: dict) -> list[dict]:
    out = []
    for fn in (
        lambda d: double_triple(d, cfg["lookback"], cfg["level_tol_pct"]),
        lambda d: flag(d),
        lambda d: triangle(d),
        lambda d: range_break(d),
    ):
        try:
            r = fn(df)
            if r:
                out.append(r)
        except Exception:
            continue
    return out


def best(df: pd.DataFrame, cfg: dict, bias: str) -> dict | None:
    matches = [m for m in detect(df, cfg) if m["direction"] == bias]
    if not matches:
        return None
    return max(matches, key=lambda m: m["strength"])
