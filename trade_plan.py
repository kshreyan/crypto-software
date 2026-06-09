"""
trade_plan.py
-------------
Turns a scored setup into illustrative entry / stop / target levels.

Honest note: these are ATR-derived reference levels for journaling and paper
trading, NOT instructions. The R:R number is arithmetic on those levels, not a
forecast. You still decide everything, ideally on paper first.
"""

from __future__ import annotations


def build(setup: dict, cfg: dict) -> dict:
    price = setup["last_close"]
    atr = setup["atr"] or (price * 0.03)  # fallback if ATR missing
    side = setup["side"]
    sl_mult = cfg["stop_atr_mult"]
    tp1_mult = cfg["tp1_atr_mult"]
    tp2_mult = cfg["tp2_atr_mult"]

    if side == "long":
        entry = price
        stop = price - sl_mult * atr
        tp1 = price + tp1_mult * atr
        tp2 = price + tp2_mult * atr
    else:
        entry = price
        stop = price + sl_mult * atr
        tp1 = price - tp1_mult * atr
        tp2 = price - tp2_mult * atr

    risk = abs(entry - stop)
    reward1 = abs(tp1 - entry)
    rr1 = round(reward1 / risk, 2) if risk else None

    # crude holding-period hint from ATR-as-%-of-price
    atr_pct = atr / price * 100 if price else 0
    if atr_pct > 6:
        hold = "a few days"
    elif atr_pct > 3:
        hold = "1-2 weeks"
    else:
        hold = "2-4 weeks"

    return {
        "entry": round(entry, 6),
        "stop": round(stop, 6),
        "tp1": round(tp1, 6),
        "tp2": round(tp2, 6),
        "risk_reward_tp1": rr1,
        "expected_hold": hold,
        "stop_reason": f"{sl_mult}x ATR ({atr:.4g}) beyond entry",
        "target_reason": f"{tp1_mult}x / {tp2_mult}x ATR projection",
    }
