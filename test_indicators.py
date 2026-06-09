"""
Sanity tests for the indicator math. These don't need network -- they run on
synthetic series with known properties. Run with:  python -m pytest -q
or just:  python tests/test_indicators.py
"""

import numpy as np
import pandas as pd

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scanner import indicators as ind


def _df(closes, vol=None):
    closes = np.asarray(closes, float)
    return pd.DataFrame({
        "open": closes,
        "high": closes * 1.01,
        "low": closes * 0.99,
        "close": closes,
        "volume": (vol if vol is not None else np.ones_like(closes) * 100),
    })


def test_rsi_all_gains_is_100():
    closes = np.arange(1, 40, dtype=float)  # strictly rising
    r = ind.rsi(pd.Series(closes), 14)
    assert r.iloc[-1] == 100.0


def test_rsi_all_losses_near_zero():
    closes = np.arange(40, 1, -1, dtype=float)  # strictly falling
    r = ind.rsi(pd.Series(closes), 14)
    assert r.iloc[-1] < 1.0


def test_rsi_in_range():
    rng = np.random.default_rng(0)
    closes = 100 + np.cumsum(rng.normal(0, 1, 200))
    r = ind.rsi(pd.Series(closes), 14).dropna()
    assert (r >= 0).all() and (r <= 100).all()


def test_macd_hist_is_macd_minus_signal():
    rng = np.random.default_rng(1)
    closes = pd.Series(100 + np.cumsum(rng.normal(0, 1, 100)))
    m = ind.macd(closes)
    diff = (m["macd"] - m["signal"] - m["hist"]).abs().max()
    assert diff < 1e-9


def test_bollinger_pct_b_bounds_on_flat_then_spike():
    closes = pd.Series([100.0] * 30 + [130.0])
    b = ind.bollinger(closes, 20, 2.0)
    # final close way above upper band -> pct_b > 1
    assert b["pct_b"].iloc[-1] > 1.0


def test_sma_equals_mean():
    closes = pd.Series(np.arange(1, 21, dtype=float))
    s = ind.sma(closes, 20)
    assert abs(s.iloc[-1] - closes.mean()) < 1e-9


def test_atr_positive():
    rng = np.random.default_rng(2)
    closes = 100 + np.cumsum(rng.normal(0, 1, 100))
    df = _df(closes)
    a = ind.atr(df, 14).dropna()
    assert (a > 0).all()


def test_volume_expansion_flag():
    closes = np.ones(30) * 100
    vol = np.r_[np.ones(29) * 100, 300]  # today 3x recent avg
    df = _df(closes, vol)
    vp = ind.volume_profile(df)
    assert vp["above_10d_avg"] is True
    assert vp["expansion_pct_vs_10d"] > 100


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for fn in fns:
        fn()
        print(f"  PASS  {fn.__name__}")
        passed += 1
    print(f"\n{passed}/{len(fns)} indicator tests passed.")
