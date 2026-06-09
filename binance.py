"""
data/binance.py
---------------
Binance USDT-M futures PUBLIC market-data provider.

Why Binance for data even from India:
  Binance *futures trading* is not offered to Indian users, but the public
  market-data REST endpoints (fapi.binance.com/fapi/v1/...) require no account,
  no API key, and no login -- you are only reading prices. You then place your
  actual trades manually on CoinDCX. Reading public price data is not trading.

  If fapi.binance.com is unreachable from your network, set
  data.base_url in config.yaml to a working mirror, or implement a Bybit
  provider against the same DataProvider interface.

Endpoints used (all public, GET):
  /fapi/v1/exchangeInfo      -> tradable perpetual symbols + listing time
  /fapi/v1/ticker/24hr       -> 24h quote volume (liquidity ranking)
  /fapi/v1/klines            -> daily OHLCV candles
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pandas as pd
import requests

from .base import DataProvider

log = logging.getLogger("scanner.data.binance")


class BinanceFutures(DataProvider):
    name = "binance_futures"

    def __init__(self, cfg: dict):
        self.base = cfg.get("base_url", "https://fapi.binance.com").rstrip("/")
        self.timeout = cfg.get("timeout_sec", 15)
        self.max_retries = cfg.get("max_retries", 4)
        self.backoff = cfg.get("retry_backoff_sec", 2)
        self.cache_dir = Path(cfg.get("cache_dir", "./.cache"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "honest-crypto-scanner/1.0"})

    # ---------------------------------------------------------------- http
    def _get(self, path: str, params: dict | None = None):
        url = f"{self.base}{path}"
        for attempt in range(1, self.max_retries + 1):
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
                # Binance signals rate limiting with 429 / 418
                if r.status_code in (429, 418):
                    wait = int(r.headers.get("Retry-After", self.backoff * attempt))
                    log.warning("Rate limited (%s). Sleeping %ss", r.status_code, wait)
                    time.sleep(wait)
                    continue
                r.raise_for_status()
                return r.json()
            except requests.RequestException as e:
                log.warning("Request failed (%d/%d) %s: %s",
                            attempt, self.max_retries, url, e)
                time.sleep(self.backoff * attempt)
        raise RuntimeError(f"Giving up on {url} after {self.max_retries} retries")

    # ------------------------------------------------------------ universe
    def liquid_universe(self, top_n: int, min_age_days: int) -> list[dict]:
        info = self._get("/fapi/v1/exchangeInfo")
        now_ms = time.time() * 1000
        perp = {}
        for s in info["symbols"]:
            if (
                s.get("contractType") == "PERPETUAL"
                and s.get("quoteAsset") == "USDT"
                and s.get("status") == "TRADING"
            ):
                onboard = s.get("onboardDate", 0)
                age_days = (now_ms - onboard) / 86_400_000 if onboard else 9999
                perp[s["symbol"]] = age_days

        tickers = self._get("/fapi/v1/ticker/24hr")
        rows = []
        for t in tickers:
            sym = t["symbol"]
            if sym not in perp:
                continue
            age = perp[sym]
            if age < min_age_days:
                continue
            rows.append({
                "symbol": sym,
                "quote_volume_24h": float(t.get("quoteVolume", 0.0)),
                "last_price": float(t.get("lastPrice", 0.0)),
                "listed_days": round(age, 0),
            })
        rows.sort(key=lambda x: x["quote_volume_24h"], reverse=True)
        return rows[:top_n]

    # -------------------------------------------------------------- candles
    def daily_candles(self, symbol: str, limit: int = 250) -> pd.DataFrame:
        raw = self._get(
            "/fapi/v1/klines",
            {"symbol": symbol, "interval": "1d", "limit": limit},
        )
        cols = [
            "open_time", "open", "high", "low", "close", "volume",
            "close_time", "quote_vol", "trades", "tb_base", "tb_quote", "ignore",
        ]
        df = pd.DataFrame(raw, columns=cols)
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = df[c].astype(float)
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        df = df.set_index("open_time")[["open", "high", "low", "close", "volume"]]
        return df
