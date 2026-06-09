"""
scoring.py
----------
Builds a per-coin "confluence score" for a given side (long/short).

READ THIS FIRST -- what the score is and isn't
----------------------------------------------
The score is a weighted count of how many standard technical conditions are
currently aligned for a setup. That is ALL it is. It is:

  * NOT a probability of profit
  * NOT validated against future returns
  * NOT a buy/sell signal

The weights below are conventional guesses, not fitted parameters. A "90" means
"lots of textbook boxes are ticked right now", which is psychologically
persuasive and statistically close to meaningless on its own. It is included so
you can rank/journal setups consistently, and so the report can explain *why*
something surfaced -- not so you can trade it blindly. Treat a high score as
"worth a closer manual look / a paper trade", never as a green light.
"""

from __future__ import annotations

import pandas as pd

from . import candlesticks, chart_patterns
from . import indicators as ind
from . import support_resistance as sr


def _trend_score(df: pd.DataFrame, side: str) -> tuple[float, str]:
    """
    Reversal logic from the spec: longs want a prior downtrend, shorts a prior
    uptrend. Measured as return over the prior ~20 candles before the last few.
    """
    if len(df) < 30:
        return 50.0, "insufficient history"
    prior = df["close"].iloc[-25:-5]
    ret = (prior.iloc[-1] - prior.iloc[0]) / prior.iloc[0]
    if side == "long":
        # bigger prior downmove -> higher reversal score
        score = max(0.0, min(100.0, -ret * 400))
        return score, f"prior move {ret*100:+.1f}%"
    else:
        score = max(0.0, min(100.0, ret * 400))
        return score, f"prior move {ret*100:+.1f}%"


def _volume_score(df: pd.DataFrame) -> tuple[float, dict]:
    vp = ind.volume_profile(df)
    if vp["above_10d_avg"]:
        exp = vp["expansion_pct_vs_10d"]
        score = min(100.0, 50 + exp)  # 50 baseline + expansion
    else:
        score = 25.0
    return max(0.0, score), vp


def _rsi_score(value: float, side: str, regime_trend: str) -> tuple[float, str]:
    if value is None or pd.isna(value):
        return 50.0, "n/a"
    trending = regime_trend in ("bullish", "bearish")
    if side == "long":
        lo, hi = (10, 55) if trending else (20, 40)
    else:
        lo, hi = (45, 90) if trending else (60, 80)
    if lo <= value <= hi:
        # peak score at band centre
        centre = (lo + hi) / 2
        span = (hi - lo) / 2
        score = 100 - (abs(value - centre) / span) * 40  # 60-100 inside band
    else:
        score = 30.0
    return max(0.0, min(100.0, score)), f"RSI {value:.0f} (band {lo}-{hi})"


def _macd_score(last, side: str) -> tuple[float, str]:
    macd_v, sig, hist = last["macd"], last["macd_signal"], last["macd_hist"]
    if side == "long":
        if macd_v > sig and hist > 0:
            return 85.0, "MACD>signal, hist+"
        if macd_v > sig:
            return 60.0, "MACD>signal"
        return 30.0, "MACD<signal"
    else:
        if macd_v < sig and hist < 0:
            return 85.0, "MACD<signal, hist-"
        if macd_v < sig:
            return 60.0, "MACD<signal"
        return 30.0, "MACD>signal"


def _bb_score(last, side: str) -> tuple[float, str]:
    pct = last["bb_pct_b"]
    if pd.isna(pct):
        return 50.0, "n/a"
    if side == "long":
        score = (1 - pct) * 100  # lower in band = better for longs
    else:
        score = pct * 100
    return max(0.0, min(100.0, score)), f"%B {pct:.2f}"


def _sr_score(srinfo: dict, side: str) -> tuple[float, str]:
    """Reward proximity to a meaningful level in the trade's favour."""
    if side == "long":
        d = srinfo.get("distance_to_support_pct")
        conf = srinfo.get("support_confidence", 0)
        if d is None:
            return 40.0, "no support found"
        prox = max(0.0, 100 - d * 15)  # within a few % of support scores high
        return min(100.0, 0.6 * prox + 0.4 * conf), f"{d:.1f}% above support"
    else:
        d = srinfo.get("distance_to_resistance_pct")
        conf = srinfo.get("resistance_confidence", 0)
        if d is None:
            return 40.0, "no resistance found"
        prox = max(0.0, 100 - d * 15)
        return min(100.0, 0.6 * prox + 0.4 * conf), f"{d:.1f}% below resistance"


def score_setup(
    df: pd.DataFrame,
    side: str,
    regime: dict,
    cfg: dict,
) -> dict | None:
    """
    Produce a confluence score + component breakdown for one coin on one side.
    Returns None if hard filters fail (candle color, BTC regime veto).
    """
    last = ind.attach_indicators(df, cfg["indicators"]).iloc[-1]
    weights = cfg["weights"]

    # ---- hard filters (binary gates, not scored) -------------------------
    candle_green = last["close"] >= last["open"]
    if side == "long" and not candle_green:
        return None
    if side == "short" and candle_green:
        return None

    from .regime import agrees_with
    allowed, regime_reason = agrees_with(regime, side)
    if not allowed:
        return None

    # ---- component scores ------------------------------------------------
    bias = "bullish" if side == "long" else "bearish"
    cs = candlesticks.best(df, bias)
    cp = chart_patterns.best(df, cfg["chart_patterns"], bias)
    srinfo = sr.analyze(df, cfg["support_resistance"])

    comp = {}
    comp["candlestick"] = (cs["strength"] if cs else 30.0)
    trend_s, trend_note = _trend_score(df, side)
    comp["trend"] = trend_s
    vol_s, vp = _volume_score(df)
    comp["volume"] = vol_s
    sr_s, sr_note = _sr_score(srinfo, side)
    comp["support_resistance"] = sr_s
    rsi_s, rsi_note = _rsi_score(float(last["rsi"]) if pd.notna(last["rsi"]) else None,
                                 side, regime["trend"])
    comp["rsi"] = rsi_s
    macd_s, macd_note = _macd_score(last, side)
    comp["macd"] = macd_s
    bb_s, bb_note = _bb_score(last, side)
    comp["bollinger"] = bb_s
    comp["dow_pattern"] = (cp["strength"] if cp else 30.0)
    comp["btc_confirmation"] = 80.0 if (
        (side == "long" and regime["macd_state"] == "bullish") or
        (side == "short" and regime["macd_state"] == "bearish")
    ) else 45.0

    total = sum(comp[k] * weights[k] for k in weights) / 100.0

    return {
        "side": side,
        "score": round(total, 1),
        "components": {k: round(v, 1) for k, v in comp.items()},
        "candle_pattern": cs["name"] if cs else None,
        "chart_pattern": cp["name"] if cp else None,
        "rsi": round(float(last["rsi"]), 1) if pd.notna(last["rsi"]) else None,
        "macd_note": macd_note,
        "bb_note": bb_note,
        "volume_expansion_pct": round(vp["expansion_pct_vs_10d"], 1)
        if vp["expansion_pct_vs_10d"] == vp["expansion_pct_vs_10d"] else None,
        "sr": srinfo,
        "sr_note": sr_note,
        "trend_note": trend_note,
        "regime_reason": regime_reason,
        "last_close": float(last["close"]),
        "atr": float(last["atr"]) if pd.notna(last["atr"]) else None,
    }
