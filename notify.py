"""
notify.py
---------
Optional Telegram + email delivery of the daily report. Both are OFF by default
in config.yaml. No secrets are hard-coded; they are read from environment
variables so you never commit keys.

  Telegram: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
  Email:    set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, EMAIL_TO
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.mime.text import MIMEText

import requests

log = logging.getLogger("scanner.notify")


def send_telegram(text: str) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        log.warning("Telegram enabled but TELEGRAM_BOT_TOKEN/CHAT_ID not set; skipping")
        return False
    # Telegram messages cap ~4096 chars; trim defensively.
    payload = {"chat_id": chat_id, "text": text[:4000]}
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=payload, timeout=15,
        )
        r.raise_for_status()
        return True
    except requests.RequestException as e:
        log.error("Telegram send failed: %s", e)
        return False


def send_email(subject: str, body: str) -> bool:
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASS")
    to_addr = os.getenv("EMAIL_TO")
    if not all([host, user, password, to_addr]):
        log.warning("Email enabled but SMTP_* env vars incomplete; skipping")
        return False
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to_addr
    try:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True
    except Exception as e:
        log.error("Email send failed: %s", e)
        return False


def dispatch(report_text: str, cfg: dict) -> None:
    nc = cfg.get("notifications", {})
    if nc.get("telegram", False):
        send_telegram(report_text)
    if nc.get("email", False):
        send_email("Crypto scanner daily report (study aid)", report_text)
