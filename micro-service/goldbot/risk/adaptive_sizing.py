"""Kelly-lite adaptive position sizing based on win/loss streaks."""

import logging

from config import (
    BASE_RISK_PCT,
    MAX_RISK_PCT,
    MIN_RISK_PCT,
    ADAPTIVE_WIN_STREAK_UP,
    ADAPTIVE_LOSS_STREAK_DOWN,
    ADAPTIVE_LOSS_STREAK_REDUCE,
    ADAPTIVE_LOSS_STREAK_WARN,
    WIN_STREAK_MILESTONE,
)
from alerts.telegram import send_message

logger = logging.getLogger(__name__)


class AdaptiveSizer:
    """Adjusts risk percentage based on recent trade outcomes."""

    def __init__(self, base_risk_pct: float = BASE_RISK_PCT) -> None:
        self._base = base_risk_pct
        self._current = base_risk_pct
        self._win_streak = 0
        self._loss_streak = 0
        self._total_wins = 0
        self._total_losses = 0

    def update(self, trade_result: str) -> None:
        """Update streak counters and adjust the risk percentage.

        Args:
            trade_result: "WIN", "LOSS", or "BE" (breakeven)
        """
        if trade_result == "WIN":
            self._win_streak += 1
            self._loss_streak = 0
            self._total_wins += 1
            self._apply_win_rules()

        elif trade_result == "LOSS":
            self._loss_streak += 1
            self._win_streak = 0
            self._total_losses += 1
            self._apply_loss_rules()

        else:  # BE — no streak change
            self._win_streak = 0
            self._loss_streak = 0
            self._current = self._base

        self._current = max(MIN_RISK_PCT, min(MAX_RISK_PCT, self._current))
        logger.info(
            "AdaptiveSizer: result=%s wins=%d losses=%d risk=%.1f%%",
            trade_result, self._win_streak, self._loss_streak, self._current,
        )

    def _apply_win_rules(self) -> None:
        if self._win_streak >= WIN_STREAK_MILESTONE:
            self._current = MAX_RISK_PCT
            msg = f"🏆 Win streak milestone: {self._win_streak} wins — locked at {MAX_RISK_PCT}% risk"
            logger.info(msg)
            send_message(msg)
        elif self._win_streak >= ADAPTIVE_WIN_STREAK_UP:
            self._current = MAX_RISK_PCT

    def _apply_loss_rules(self) -> None:
        if self._loss_streak >= ADAPTIVE_LOSS_STREAK_WARN:
            self._current = MIN_RISK_PCT
            msg = (
                f"⚠️ 3 consecutive losses — risk reduced to {MIN_RISK_PCT}% "
                f"(loss streak: {self._loss_streak})"
            )
            logger.warning(msg)
            send_message(msg)
        elif self._loss_streak >= ADAPTIVE_LOSS_STREAK_REDUCE:
            self._current = max(MIN_RISK_PCT, self._base * 0.67)
        elif self._loss_streak >= ADAPTIVE_LOSS_STREAK_DOWN:
            self._current = self._base

    def get_current_risk_pct(self) -> float:
        """Return the current risk percentage to use for the next trade."""
        return self._current

    def reset(self) -> None:
        """Reset to base risk (call after a daily reset if desired)."""
        self._win_streak = 0
        self._loss_streak = 0
        self._current = self._base

    @property
    def stats(self) -> dict:
        """Return a summary dict for logging/reporting."""
        total = self._total_wins + self._total_losses
        win_rate = (self._total_wins / total * 100) if total > 0 else 0.0
        return {
            "current_risk_pct": self._current,
            "win_streak": self._win_streak,
            "loss_streak": self._loss_streak,
            "total_wins": self._total_wins,
            "total_losses": self._total_losses,
            "win_rate": round(win_rate, 1),
        }
