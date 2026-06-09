"""
indicators.py
-------------
Standard technical indicators computed from daily OHLCV data.

These match the formulas TradingView uses (Wilder's RSI, EMA-based MACD,
20-period SMA Bollinger Bands, Wilder's ATR) so numbers line up with what
you see on a chart. Nothing here is a "signal" -- it is just arithmetic on
price history. How the numbers get interpreted lives in scoring.py, and the
honest caveats live in the README.

All functions take a pandas DataFrame with columns:
    open, high, low, close, volume   (index = candle open time, UTC)
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential moving average (same recursion TradingView uses)."""
    return series.ewm(span=period, adjust=False).mean()


def sma(series: pd.Series, period: int) -> pd.Series:
    """Simple moving average."""
    return series.rolling(window=period, min_periods=period).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Wilder's RSI (the default on TradingView).
    Uses Wilder smoothing (alpha = 1/period), not a simple rolling mean.
    """
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    # Wilder smoothing == EMA with alpha = 1/period
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out = 100 - (100 / (1 + rs))
    # If avg_loss == 0 over the window, RSI is 100 by definition.
    out = out.where(avg_loss != 0, 100.0)
    return out


def macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    MACD line, signal line, histogram. Standard 12/26/9 EMA setup.
    Returns a DataFrame with columns: macd, signal, hist.
    """
    macd_line = ema(close, fast) - ema(close, slow)
    signal_line = ema(macd_line, signal)
    hist = macd_line - signal_line
    return pd.DataFrame(
        {"macd": macd_line, "signal": signal_line, "hist": hist}
    )


def bollinger(
    close: pd.Series,
    period: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Bollinger Bands: 20 SMA middle band, +/- num_std standard deviations.
    Returns columns: middle, upper, lower, pct_b, bandwidth.

    pct_b = where price sits inside the bands (0 = lower, 1 = upper).
    bandwidth = (upper - lower) / middle, a volatility/squeeze proxy.
    """
    middle = sma(close, period)
    # population std to match common charting libs; ddof=0
    std = close.rolling(window=period, min_periods=period).std(ddof=0)
    upper = middle + num_std * std
    lower = middle - num_std * std
    width = (upper - lower)
    pct_b = (close - lower) / width.replace(0.0, np.nan)
    bandwidth = width / middle.replace(0.0, np.nan)
    return pd.DataFrame(
        {
            "middle": middle,
            "upper": upper,
            "lower": lower,
            "pct_b": pct_b,
            "bandwidth": bandwidth,
        }
    )


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Wilder's Average True Range. Used for volatility-scaled stop/target
    distances in the (illustrative) trade plan.
    """
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def volume_profile(df: pd.DataFrame) -> dict:
    """
    Today's volume vs trailing averages. Returns a small dict of facts
    (no judgement applied here).
    """
    vol = df["volume"]
    today = float(vol.iloc[-1])
    avg10 = float(vol.iloc[-11:-1].mean()) if len(vol) >= 11 else float("nan")
    avg20 = float(vol.iloc[-21:-1].mean()) if len(vol) >= 21 else float("nan")
    expansion = (today / avg10 - 1.0) * 100 if avg10 and not np.isnan(avg10) else float("nan")
    return {
        "today": today,
        "avg_10d": avg10,
        "avg_20d": avg20,
        "expansion_pct_vs_10d": expansion,
        "above_10d_avg": bool(today > avg10) if not np.isnan(avg10) else False,
    }


def attach_indicators(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """
    Convenience: attach all indicator columns to a copy of the OHLCV frame.
    cfg is the 'indicators' block from config.yaml.
    """
    out = df.copy()
    out["rsi"] = rsi(out["close"], cfg["rsi_period"])
    m = macd(out["close"], cfg["macd_fast"], cfg["macd_slow"], cfg["macd_signal"])
    out["macd"], out["macd_signal"], out["macd_hist"] = m["macd"], m["signal"], m["hist"]
    b = bollinger(out["close"], cfg["bb_period"], cfg["bb_std"])
    for col in ["middle", "upper", "lower", "pct_b", "bandwidth"]:
        out[f"bb_{col}"] = b[col]
    out["atr"] = atr(out, cfg["atr_period"])
    out["sma_50"] = sma(out["close"], 50)
    out["sma_200"] = sma(out["close"], 200)
    return out
