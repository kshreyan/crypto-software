"""
support_resistance.py
----------------------
Finds horizontal support / resistance from swing pivots over a lookback
window, then clusters nearby pivots into levels.

Honest note: S/R levels are inherently fuzzy. Different lookbacks and
clustering tolerances produce different levels, and price respecting a level
in the past does not guarantee it again. Treat these as "areas worth watching"
for journaling, not precise lines.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def swing_points(df: pd.DataFrame, left: int = 3, right: int = 3) -> tuple[list, list]:
    """
    Identify swing highs and swing lows. A swing high at index i means
    df.high[i] is the max within [i-left, i+right]. Returns lists of
    (timestamp, price).
    """
    highs, lows = [], []
    h = df["high"].values
    l = df["low"].values
    idx = df.index
    n = len(df)
    for i in range(left, n - right):
        window_h = h[i - left:i + right + 1]
        window_l = l[i - left:i + right + 1]
        if h[i] == window_h.max() and (window_h == h[i]).sum() == 1:
            highs.append((idx[i], float(h[i])))
        if l[i] == window_l.min() and (window_l == l[i]).sum() == 1:
            lows.append((idx[i], float(l[i])))
    return highs, lows


def _cluster(levels: list[float], tol_pct: float) -> list[tuple[float, int]]:
    """
    Cluster nearby price levels. Returns (level_price, touch_count) sorted by
    touch_count desc. tol_pct e.g. 0.02 = group levels within 2% of each other.
    """
    if not levels:
        return []
    levels = sorted(levels)
    clusters: list[list[float]] = [[levels[0]]]
    for lv in levels[1:]:
        if abs(lv - clusters[-1][-1]) / clusters[-1][-1] <= tol_pct:
            clusters[-1].append(lv)
        else:
            clusters.append([lv])
    out = [(float(np.mean(c)), len(c)) for c in clusters]
    out.sort(key=lambda x: x[1], reverse=True)
    return out


def analyze(df: pd.DataFrame, cfg: dict) -> dict:
    """
    Build support/resistance picture relative to the latest close.
    cfg = 'support_resistance' block from config.
    """
    price = float(df["close"].iloc[-1])
    highs, lows = swing_points(df, cfg["pivot_left"], cfg["pivot_right"])
    tol = cfg["cluster_tol_pct"]

    res_levels = _cluster([p for _, p in highs if p > price], tol)
    sup_levels = _cluster([p for _, p in lows if p < price], tol)

    nearest_res = min((lv for lv, _ in res_levels), default=None,
                      key=lambda x: abs(x - price)) if res_levels else None
    nearest_sup = max((lv for lv, _ in sup_levels), default=None,
                      key=lambda x: x) if sup_levels else None
    # nearest support BELOW price = the highest support under price
    if sup_levels:
        below = [lv for lv, _ in sup_levels if lv < price]
        nearest_sup = max(below) if below else None

    def touches(levels, target):
        for lv, cnt in levels:
            if target is not None and abs(lv - target) / target < 1e-9:
                return cnt
        return 0

    dist_res = ((nearest_res - price) / price * 100) if nearest_res else None
    dist_sup = ((price - nearest_sup) / price * 100) if nearest_sup else None

    # crude confidence: more touches => higher, capped
    res_conf = min(100, touches(res_levels, nearest_res) * 30) if nearest_res else 0
    sup_conf = min(100, touches(sup_levels, nearest_sup) * 30) if nearest_sup else 0

    return {
        "price": price,
        "nearest_support": nearest_sup,
        "nearest_resistance": nearest_res,
        "distance_to_support_pct": dist_sup,
        "distance_to_resistance_pct": dist_res,
        "support_confidence": res_conf if False else sup_conf,
        "resistance_confidence": res_conf,
        "all_supports": sup_levels[:5],
        "all_resistances": res_levels[:5],
    }
