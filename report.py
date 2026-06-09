"""
report.py
---------
Builds the human-readable daily report and the CSV / Excel exports.

The report leads with a disclaimer every single day on purpose. The whole point
of this tool is to stay honest about what it is: a study aid, not a signal feed.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

DISCLAIMER = (
    "STUDY AID -- NOT TRADING ADVICE. Scores are a weighted count of technical\n"
    "conditions currently aligned; they are NOT validated probabilities of\n"
    "profit. Patterns appear constantly in noisy data. Paper trade first, size\n"
    "tiny, and treat every line below as a prompt to do your own checking."
)


def _fmt(v, nd=4):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:,.{nd}f}"
    return str(v)


def render_text(regime: dict, longs: list[dict], shorts: list[dict],
                final: dict, cfg: dict) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sep = "=" * 60
    lines = [sep, "CRYPTO FUTURES DAILY SCANNER REPORT (study aid)", now, sep, "",
             DISCLAIMER, "", "-" * 60,
             f"BTC REGIME : {regime['trend'].upper()}  |  daily candle: {regime['candle']}",
             f"BTC detail : RSI {regime['rsi']}  MACD {regime['macd_state']}  "
             f"%B {regime['bb_pct']}  (50SMA {_fmt(regime['sma50'])})",
             "-" * 60, ""]

    def block(title, items):
        out = [f"## {title}", ""]
        if not items:
            out += ["  (none cleared the filters today)", ""]
            return out
        for i, it in enumerate(items, 1):
            s, tp = it["setup"], it["plan"]
            out += [
                f"{i}. {it['symbol']}   confluence {s['score']}   "
                f"[hold ~{tp['expected_hold']}]",
                f"     candle: {s['candle_pattern'] or '-'} | "
                f"chart: {s['chart_pattern'] or '-'} | "
                f"vol: {('+' + str(s['volume_expansion_pct']) + '%') if s['volume_expansion_pct'] else '-'}",
                f"     RSI {s['rsi']} | {s['macd_note']} | {s['bb_note']} | {s['sr_note']}",
                f"     entry {_fmt(tp['entry'])}  SL {_fmt(tp['stop'])}  "
                f"TP1 {_fmt(tp['tp1'])}  TP2 {_fmt(tp['tp2'])}  R:R(TP1) {tp['risk_reward_tp1']}",
                f"     why surfaced: trend {s['trend_note']}; {s['regime_reason']}",
                "",
            ]
        return out

    lines += block("TOP LONG CANDIDATES", longs)
    lines += block("TOP SHORT CANDIDATES", shorts)

    lines += ["-" * 60, "## FINAL SHORTLIST (highest confluence only)", ""]
    thr = cfg["selection"]["min_score"]
    if final["long"] is None and final["short"] is None:
        lines += [f"  NO SETUP cleared the {thr} confluence bar today.",
                  "  That is a normal and good outcome. Do nothing.", ""]
    else:
        if final["long"]:
            lines.append(f"  Best long : {final['long']['symbol']} "
                         f"(confluence {final['long']['setup']['score']})")
        if final["short"]:
            lines.append(f"  Best short: {final['short']['symbol']} "
                         f"(confluence {final['short']['setup']['score']})")
        lines += ["",
                  "  Reminder: a high confluence score is NOT a probability of",
                  "  profit. Confirm manually, paper trade, size tiny.", ""]
    lines += [sep]
    return "\n".join(lines)


def _flat_rows(side_label, items):
    rows = []
    for it in items:
        s, tp = it["setup"], it["plan"]
        rows.append({
            "side": side_label,
            "symbol": it["symbol"],
            "confluence_score": s["score"],
            "candle_pattern": s["candle_pattern"],
            "chart_pattern": s["chart_pattern"],
            "rsi": s["rsi"],
            "volume_exp_pct": s["volume_expansion_pct"],
            "entry": tp["entry"],
            "stop": tp["stop"],
            "tp1": tp["tp1"],
            "tp2": tp["tp2"],
            "rr_tp1": tp["risk_reward_tp1"],
            "expected_hold": tp["expected_hold"],
        })
    return rows


def export_csv(longs, shorts, out_dir: str) -> str:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    path = Path(out_dir) / f"scan_{stamp}.csv"
    rows = _flat_rows("LONG", longs) + _flat_rows("SHORT", shorts)
    if not rows:
        rows = [{"side": "NONE", "symbol": "no_setups_today"}]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return str(path)


def export_excel(longs, shorts, regime, out_dir: str) -> str | None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError:
        return None
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    path = Path(out_dir) / f"scan_{stamp}.xlsx"

    wb = Workbook()
    ws = wb.active
    ws.title = "setups"
    ws["A1"] = "STUDY AID -- scores are NOT validated probabilities of profit."
    ws["A1"].font = Font(bold=True, color="B00000")
    ws["A2"] = (f"BTC regime: {regime['trend']} | candle {regime['candle']} | "
                f"RSI {regime['rsi']} | MACD {regime['macd_state']}")

    rows = _flat_rows("LONG", longs) + _flat_rows("SHORT", shorts)
    if rows:
        headers = list(rows[0].keys())
        for j, hcell in enumerate(headers, 1):
            cell = ws.cell(row=4, column=j, value=hcell)
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="DDDDDD")
        for i, row in enumerate(rows, 5):
            for j, key in enumerate(headers, 1):
                ws.cell(row=i, column=j, value=row[key])
    wb.save(path)
    return str(path)
