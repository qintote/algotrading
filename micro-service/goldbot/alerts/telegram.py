"""Telegram alert sender."""

import logging
from typing import Optional

import requests

from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.telegram.org/bot{token}/sendMessage"


def send_message(text: str, parse_mode: str = "HTML") -> bool:
    """Send a Telegram message to the configured chat.

    Returns True on success. Silently logs and returns False on error
    so a Telegram failure never crashes the bot.
    """
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        logger.debug("Telegram not configured — skipping message: %s", text[:60])
        return False

    url = _BASE_URL.format(token=TELEGRAM_TOKEN)
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        return True
    except requests.exceptions.RequestException as exc:
        logger.warning("Telegram send failed: %s", exc)
        return False


def send_trade_alert(signal: dict, lot: float, ticket: Optional[int] = None) -> bool:
    """Format and send a trade entry alert."""
    direction = signal.get("signal", "?")
    entry = signal.get("entry", 0)
    stop = signal.get("stop", 0)
    tp1 = signal.get("tp1", 0)
    tp2 = signal.get("tp2", 0)
    score = signal.get("score", 0)
    reason = signal.get("reason", "")
    regime = signal.get("regime", "")

    icon = "🟢" if direction == "BUY" else "🔴"
    ticket_str = f"#{ticket}" if ticket else "pending"

    msg = (
        f"{icon} <b>NEW TRADE — {direction} XAUUSD</b>\n"
        f"Ticket: {ticket_str} | {lot:.2f} lots\n"
        f"Entry: <b>{entry:.2f}</b>\n"
        f"SL: {stop:.2f} | TP1: {tp1:.2f} | TP2: {tp2:.2f}\n"
        f"Score: {score}/100 | {reason}\n"
        f"Regime: {regime}"
    )
    return send_message(msg)


def send_daily_summary(stats: dict) -> bool:
    """Format and send the end-of-day performance summary."""
    msg = (
        f"📈 <b>Daily Summary — {stats.get('date', '')}</b>\n"
        f"Trades: {stats.get('total_trades', 0)} | "
        f"Wins: {stats.get('wins', 0)} | "
        f"Losses: {stats.get('losses', 0)}\n"
        f"Win Rate: {stats.get('win_rate', 0):.1f}%\n"
        f"P&L: {stats.get('pnl', 0):+.2f} | DD: {stats.get('max_dd', 0):.2f}%\n"
        f"Balance: {stats.get('balance', 0):.2f}"
    )
    return send_message(msg)
