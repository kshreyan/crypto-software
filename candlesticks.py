"""
candlesticks.py
---------------
Detects classic candlestick patterns on the most recent daily candle(s).

Honest note: candlestick patterns are descriptive, not predictive. They occur
constantly in noisy data (including random walks). A "strength" number here
just measures how cleanly the candle geometry matches the textbook shape -- it
says nothing about whether the next move pays. It feeds the confluence score
as one input among many; it is not a buy/sell trigger.

Each detector returns None or a dict:
    {name, direction ('bullish'|'bearish'|'neutral'), strength 0-100}
"""

from __future__ import annotations

import pandas as pd


def _body(o, c):
    return abs(c - o)


def _range(h, l):
    return max(h - l, 1e-12)


def _upper_wick(o, h, c):
    return h - max(o, c)


def _lower_wick(o, l, c):
    return min(o, c) - l


# ---------------------------------------------------------------- single candle

def hammer(o, h, l, c):
    rng = _range(h, l)
    body = _body(o, c)
    lower = _lower_wick(o, l, c)
    upper = _upper_wick(o, h, c)
    if body == 0:
        return None
    if lower >= 2 * body and upper <= 0.3 * body and body / rng < 0.4:
        strength = min(100, int((lower / body) * 25))
        return {"name": "Hammer", "direction": "bullish", "strength": strength}
    return None


def inverted_hammer(o, h, l, c):
    rng = _range(h, l)
    body = _body(o, c)
    lower = _lower_wick(o, l, c)
    upper = _upper_wick(o, h, c)
    if body == 0:
        return None
    if upper >= 2 * body and lower <= 0.3 * body and body / rng < 0.4:
        strength = min(100, int((upper / body) * 25))
        return {"name": "Inverted Hammer", "direction": "bullish", "strength": strength}
    return None


def shooting_star(o, h, l, c):
    rng = _range(h, l)
    body = _body(o, c)
    lower = _lower_wick(o, l, c)
    upper = _upper_wick(o, h, c)
    if body == 0:
        return None
    if upper >= 2 * body and lower <= 0.3 * body and c < o:
        strength = min(100, int((upper / body) * 25))
        return {"name": "Shooting Star", "direction": "bearish", "strength": strength}
    return None


def doji(o, h, l, c):
    rng = _range(h, l)
    body = _body(o, c)
    if body / rng <= 0.1:
        upper = _upper_wick(o, h, c)
        lower = _lower_wick(o, l, c)
        if lower > 2 * upper and lower / rng > 0.6:
            return {"name": "Dragonfly Doji", "direction": "bullish", "strength": 55}
        if upper > 2 * lower and upper / rng > 0.6:
            return {"name": "Gravestone Doji", "direction": "bearish", "strength": 55}
        return {"name": "Doji", "direction": "neutral", "strength": 40}
    return None


def marubozu(o, h, l, c):
    rng = _range(h, l)
    body = _body(o, c)
    if body / rng >= 0.95:
        direction = "bullish" if c > o else "bearish"
        return {"name": "Marubozu", "direction": direction, "strength": 70}
    return None


# -------------------------------------------------------------------- two candle

def engulfing(prev, cur):
    po, pc = prev["open"], prev["close"]
    o, c = cur["open"], cur["close"]
    pbody = _body(po, pc)
    body = _body(o, c)
    if body <= pbody:
        return None
    # bullish: prev red, cur green, cur body engulfs prev body
    if pc < po and c > o and c >= po and o <= pc:
        return {"name": "Bullish Engulfing", "direction": "bullish", "strength": 75}
    if pc > po and c < o and c <= po and o >= pc:
        return {"name": "Bearish Engulfing", "direction": "bearish", "strength": 75}
    return None


def piercing_dark_cloud(prev, cur):
    po, pc = prev["open"], prev["close"]
    o, c = cur["open"], cur["close"]
    pmid = (po + pc) / 2
    # Piercing: prev red, cur opens below prev low-ish, closes above midpoint
    if pc < po and o < pc and c > pmid and c < po:
        return {"name": "Piercing Pattern", "direction": "bullish", "strength": 65}
    if pc > po and o > pc and c < pmid and c > po:
        return {"name": "Dark Cloud Cover", "direction": "bearish", "strength": 65}
    return None


def harami(prev, cur):
    po, pc = prev["open"], prev["close"]
    o, c = cur["open"], cur["close"]
    pbody = _body(po, pc)
    body = _body(o, c)
    if pbody == 0 or body >= pbody:
        return None
    hi, lo = max(po, pc), min(po, pc)
    if max(o, c) <= hi and min(o, c) >= lo:
        direction = "bullish" if pc < po else "bearish"
        return {"name": "Harami", "direction": direction, "strength": 50}
    return None


# ------------------------------------------------------------------ three candle

def star(c1, c2, c3):
    # Morning star (bullish) / Evening star (bearish)
    b1 = _body(c1["open"], c1["close"])
    b2 = _body(c2["open"], c2["close"])
    b3 = _body(c3["open"], c3["close"])
    if b2 > 0.5 * b1:
        return None  # middle candle should be small
    # Morning star
    if c1["close"] < c1["open"] and c3["close"] > c3["open"] and \
       c3["close"] > (c1["open"] + c1["close"]) / 2:
        return {"name": "Morning Star", "direction": "bullish", "strength": 80}
    # Evening star
    if c1["close"] > c1["open"] and c3["close"] < c3["open"] and \
       c3["close"] < (c1["open"] + c1["close"]) / 2:
        return {"name": "Evening Star", "direction": "bearish", "strength": 80}
    return None


def soldiers_crows(c1, c2, c3):
    greens = [x["close"] > x["open"] for x in (c1, c2, c3)]
    reds = [x["close"] < x["open"] for x in (c1, c2, c3)]
    rising = c1["close"] < c2["close"] < c3["close"]
    falling = c1["close"] > c2["close"] > c3["close"]
    if all(greens) and rising:
        return {"name": "Three White Soldiers", "direction": "bullish", "strength": 78}
    if all(reds) and falling:
        return {"name": "Three Black Crows", "direction": "bearish", "strength": 78}
    return None


def detect(df: pd.DataFrame) -> list[dict]:
    """
    Run all detectors against the latest candle(s). Returns a list of matches
    (may be empty). The most recent candle is df.iloc[-1].
    """
    out: list[dict] = []
    if len(df) < 3:
        return out
    c3 = df.iloc[-1]
    c2 = df.iloc[-2]
    c1 = df.iloc[-3]

    o, h, l, c = c3["open"], c3["high"], c3["low"], c3["close"]
    for fn in (hammer, inverted_hammer, shooting_star, doji, marubozu):
        r = fn(o, h, l, c)
        if r:
            out.append(r)
    for fn in (engulfing, piercing_dark_cloud, harami):
        r = fn(c2, c3)
        if r:
            out.append(r)
    for fn in (star, soldiers_crows):
        r = fn(c1, c2, c3)
        if r:
            out.append(r)
    return out


def best(df: pd.DataFrame, bias: str) -> dict | None:
    """
    Return the strongest pattern matching the requested bias
    ('bullish' for longs, 'bearish' for shorts), or None.
    """
    matches = [m for m in detect(df) if m["direction"] == bias]
    if not matches:
        return None
    return max(matches, key=lambda m: m["strength"])
