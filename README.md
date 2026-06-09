# Honest Crypto Futures Scanner

A daily screener for liquid USDT-perpetual cryptocurrencies. It pulls daily
candles, computes the standard indicator + pattern stack (RSI, MACD, Bollinger,
candlesticks, Dow-style chart patterns, support/resistance, volume, BTC regime),
ranks setups by a transparent confluence score, and writes a daily report +
CSV/Excel exports.

It is built as a **research and learning tool**, not a signal feed. Read the
next section before doing anything else.

---

## Read this first (what this is and isn't)

This scanner can tell you, every day, *which coins currently have the most
textbook technical conditions lined up*. That is a genuinely useful thing for
learning how setups form and resolve. What it **cannot** do — and what no
combination of RSI/MACD/patterns can reliably do — is tell you which trades will
make money.

Concretely:

- **The "confluence score" is not a probability.** It is a weighted count of
  how many conditions are aligned right now. A 90 means "lots of boxes ticked",
  which is persuasive and close to meaningless on its own. The weights in
  `config.yaml` are conventional guesses, not fitted parameters.
- **The pattern engine always finds something.** Across 100 coins daily it will
  reliably surface a "Bull Flag, RSI 38, volume +45%". That is the machine
  working as designed, not evidence of an edge. Patterns appear in pure random
  walks too.
- **The backtester is a trap if you tune it.** See the long header comment in
  `scanner/backtest.py`. A pretty curve from tuned thresholds dies live.
- **Leverage + small capital + beginner = strongly negative expected value.**
  Fees, funding, and liquidations grind small leveraged accounts down. The
  polished output does not change that; it just makes it easier to trust.

So use this to **study and paper trade**. If you do eventually risk real money,
size it so small that a total wipeout is just tuition, and treat every line in
the report as a prompt to do your own checking — never as a green light.

Auto-execution to CoinDCX is **deliberately not included.** Wiring automated
leveraged orders is the fastest way to turn a learning project into a liquidated
account. If you ever add it, do it manually and consciously, not from this repo.

---

## How the data works (India note)

Binance **futures trading** is not available to Indian users — but this tool
never trades on Binance. It only reads Binance's **public market-data API**
(`fapi.binance.com`), which needs no account, no key, and no login. Reading
public prices is not trading. You then place your actual trades **manually on
CoinDCX** (or wherever), using these numbers as study input.

If `fapi.binance.com` is unreachable from your network, change `data.base_url`
in `config.yaml`, or implement a Bybit provider against the `DataProvider`
interface in `scanner/data/base.py`.

Tax reality that quietly worsens every result: Indian crypto gains are taxed at
a flat ~30% (+cess) with a 1% TDS per trade and **no offsetting of losses**.
That makes frequent leveraged trading even harder to come out ahead on.

---

## Install

```bash
cd crypto_scanner
python -m venv .venv && source .venv/bin/activate    # optional
pip install -r requirements.txt
```

## Run

```bash
python run_scan.py universe            # show the 100 most liquid USDT perps
python run_scan.py scan                # run the daily scan, print + export
python run_scan.py scan --no-export    # print only
python run_scan.py backtest --symbol SOLUSDT --side long
```

Outputs land in `./reports/` (CSV + XLSX) and the report also prints to stdout.
Run it **after the daily candle closes (00:00 UTC)**. Example cron at 00:10 UTC:

```
10 0 * * *  cd /path/to/crypto_scanner && /usr/bin/python3 run_scan.py scan
```

## Optional alerts

Off by default. Set `notifications.telegram` / `notifications.email` to `true`
in `config.yaml` and provide credentials via environment variables (never commit
them):

```
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, EMAIL_TO
```

---

## Architecture

```
crypto_scanner/
├── config.yaml              # every tunable threshold + weight
├── run_scan.py              # CLI: scan / backtest / universe
└── scanner/
    ├── config.py            # config loader + logging
    ├── data/
    │   ├── base.py          # DataProvider interface
    │   └── binance.py       # Binance USDT-M public-data provider
    ├── indicators.py        # RSI, MACD, Bollinger, SMA/EMA, ATR, volume
    ├── candlesticks.py      # single/two/three-candle patterns
    ├── chart_patterns.py    # double/triple tops & bottoms, flags, triangles
    ├── support_resistance.py# swing pivots -> clustered S/R levels
    ├── regime.py            # BTC daily regime filter
    ├── scoring.py           # confluence score (honest, transparent)
    ├── trade_plan.py        # ATR-based illustrative entry/SL/TP
    ├── report.py            # text report + CSV/Excel export
    ├── notify.py            # optional Telegram/email
    ├── backtest.py          # conservative walk-forward backtest
    └── pipeline.py          # orchestrates a daily scan
```

Each stage is independent — swap the data provider, change weights, or add a
pattern detector without touching the rest.

## Tests

```bash
python tests/test_indicators.py        # or: python -m pytest -q
```

## A reasonable way to actually use this

1. Run `scan` daily for a few weeks **without trading**. Save the reports.
2. Each day, look up what the flagged setups actually did afterward. Keep a
   journal. You will quickly see how often "confluence 90" went nowhere.
3. If and only if you still want to trade, paper trade the shortlist for a
   month. Compare paper results to the scanner's implied expectations.
4. Only then, if the journal genuinely supports it, risk tiny real size.

Most people who do steps 1–2 honestly decide the leveraged version isn't worth
it. That is the tool doing its job.
