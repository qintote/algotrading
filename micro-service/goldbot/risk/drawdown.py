"""Daily drawdown tracker with kill switch."""

import logging
from datetime import datetime, timezone, timedelta

from config import MAX_DD_PCT, WARN_DD_PCT
from alerts.telegram import send_message

logger = logging.getLogger(__name__)

GST = timezone(timedelta(hours=4))


class DrawdownManager:
    """Tracks intraday drawdown and enforces the 5% kill switch."""

    def __init__(self) -> None:
        self._day_start_balance: float = 0.0
        self._current_balance: float = 0.0
        self._kill_switch_triggered: bool = False
        self._warned: bool = False
        self._trades_today: int = 0
        self._reset_date: str = ""

    def reset_daily(self, balance: float) -> None:
        """Set the opening balance for the new trading day.

        Call once per day, e.g. at midnight GST.
        """
        today = datetime.now(tz=GST).strftime("%Y-%m-%d")
        self._day_start_balance = balance
        self._current_balance = balance
        self._kill_switch_triggered = False
        self._warned = False
        self._trades_today = 0
        self._reset_date = today
        logger.info("DrawdownManager reset — start balance=%.2f, date=%s", balance, today)

    def update(self, current_balance: float) -> None:
        """Update current balance and check drawdown thresholds."""
        self._current_balance = current_balance

        if self._day_start_balance <= 0:
            return

        dd_pct = self.get_dd_pct()

        if dd_pct >= MAX_DD_PCT and not self._kill_switch_triggered:
            self._kill_switch_triggered = True
            msg = (
                f"⛔ KILL SWITCH TRIGGERED — {dd_pct:.2f}% daily drawdown\n"
                f"Start: {self._day_start_balance:.2f} | Current: {current_balance:.2f}\n"
                f"All new trades blocked for the rest of the day."
            )
            logger.critical(msg)
            send_message(msg)

        elif dd_pct >= WARN_DD_PCT and not self._warned:
            self._warned = True
            msg = (
                f"⚠️ Drawdown warning: {dd_pct:.2f}% reached\n"
                f"New lot sizes reduced by 50%. Kill switch at {MAX_DD_PCT}%."
            )
            logger.warning(msg)
            send_message(msg)

    def get_dd_pct(self) -> float:
        """Return the current drawdown percentage from the day's opening balance."""
        if self._day_start_balance <= 0:
            return 0.0
        dd = (self._day_start_balance - self._current_balance) / self._day_start_balance * 100.0
        return max(dd, 0.0)

    def is_kill_switch_triggered(self) -> bool:
        """Return True if the 5% daily loss limit has been hit."""
        return self._kill_switch_triggered

    def get_lot_multiplier(self) -> float:
        """Return a lot multiplier based on current drawdown level.

        0–3% DD:  1.0 (full size)
        3–5% DD:  0.5 (reduced)
        ≥5% DD:   0.0 (no new trades)
        """
        dd = self.get_dd_pct()
        if dd >= MAX_DD_PCT:
            return 0.0
        if dd >= WARN_DD_PCT:
            return 0.5
        return 1.0

    def increment_trade_count(self) -> None:
        """Increment today's trade counter."""
        self._trades_today += 1

    def get_status(self) -> dict:
        """Return a status dict for logging and reporting."""
        return {
            "dd_pct": round(self.get_dd_pct(), 2),
            "start_balance": self._day_start_balance,
            "current_balance": self._current_balance,
            "remaining_risk_pct": max(0.0, MAX_DD_PCT - self.get_dd_pct()),
            "kill_switch": self._kill_switch_triggered,
            "trades_today": self._trades_today,
            "date": self._reset_date,
        }
