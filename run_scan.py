#!/usr/bin/env python3
"""
run_scan.py
-----------
Command-line entry point.

  python run_scan.py scan                 # run today's scan, print + export
  python run_scan.py scan --no-export     # just print
  python run_scan.py backtest --symbol SOLUSDT --side long
  python run_scan.py universe             # show the liquid universe only

Schedule the daily scan with cron AFTER the daily candle closes (00:00 UTC),
e.g. run at 00:10 UTC:
  10 0 * * *  cd /path/to/crypto_scanner && /usr/bin/python3 run_scan.py scan
"""

from __future__ import annotations

import argparse
import logging

from scanner.config import load_config, setup_logging

log = logging.getLogger("scanner.cli")


def cmd_scan(cfg, args):
    from scanner import pipeline, report, notify

    result = pipeline.run_scan(cfg)
    text = report.render_text(
        result["regime"], result["longs"], result["shorts"],
        result["final"], cfg,
    )
    print("\n" + text + "\n")

    if not args.no_export:
        out = cfg["output"]["dir"]
        csv_path = report.export_csv(result["longs"], result["shorts"], out)
        xlsx_path = report.export_excel(
            result["longs"], result["shorts"], result["regime"], out
        )
        log.info("CSV  -> %s", csv_path)
        if xlsx_path:
            log.info("XLSX -> %s", xlsx_path)
    notify.dispatch(text, cfg)


def cmd_backtest(cfg, args):
    from scanner import backtest
    from scanner.data.binance import BinanceFutures

    provider = BinanceFutures(cfg["data"])
    candles = provider.daily_candles(args.symbol, cfg["data"]["candle_history"])
    btc = provider.daily_candles("BTCUSDT", cfg["data"]["candle_history"])
    res = backtest.run(candles, btc, cfg, side=args.side)
    print("\n=== BACKTEST (read backtest.py header before trusting this) ===")
    for k, v in res.items():
        print(f"  {k:28s}: {v}")
    print()


def cmd_universe(cfg, args):
    from scanner.data.binance import BinanceFutures

    provider = BinanceFutures(cfg["data"])
    uni = provider.liquid_universe(
        cfg["universe"]["top_n"], cfg["universe"]["min_age_days"]
    )
    print(f"\nTop {len(uni)} liquid USDT perps by 24h quote volume:\n")
    for i, r in enumerate(uni, 1):
        print(f"  {i:3d}. {r['symbol']:16s} "
              f"vol ${r['quote_volume_24h']/1e6:,.1f}M  "
              f"age {int(r['listed_days'])}d")
    print()


def main():
    p = argparse.ArgumentParser(description="Honest crypto futures scanner (study aid)")
    p.add_argument("--config", default="config.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="run the daily scan")
    s.add_argument("--no-export", action="store_true")
    s.set_defaults(func=cmd_scan)

    b = sub.add_parser("backtest", help="walk-forward backtest one symbol")
    b.add_argument("--symbol", required=True)
    b.add_argument("--side", choices=["long", "short"], default="long")
    b.set_defaults(func=cmd_backtest)

    u = sub.add_parser("universe", help="print the liquid universe")
    u.set_defaults(func=cmd_universe)

    args = p.parse_args()
    cfg = load_config(args.config)
    setup_logging(cfg.get("logging", {}).get("level", "INFO"),
                  cfg.get("logging", {}).get("file", "scanner.log"))
    args.func(cfg, args)


if __name__ == "__main__":
    main()
