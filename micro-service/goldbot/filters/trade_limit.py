"""Trade gate — position limits, drawdown gates, floating loss protection."""

import logging

import MetaTrader5 as mt5  # type: ignore

from config import (
    MAX_POSITIONS_PER_DIRECTION,
    MAX_TOTAL_POSITIONS,
    MAX_DD_PCT,
    MAX_FLOATING_LOSS_PCT,
    MAGIC_NUMBER,
    SYMBOL,
)
from core.account import get_open_positions, get_balance

logger = logging.getLogger(__name__)


class TradeFilter:
    """Enforces position limits and risk-based trading gates."""

    def __init__(self) -> None:
        self._block_reason: str = ""

    def can_open_trade(
        self,
        direction: str,
        current_dd_pct: float,
        floating_pnl: float,
        symbol: str = SYMBOL,
    ) -> bool:
        """Return True if a new trade in *direction* is permitted.

        Blocks when:
        - Daily DD ≥ 5% (kill switch)
        - Floating loss > 3% of balance (protect open trades)
        - Already at max positions per direction
        - Already at max total simultaneous positions

        Args:
            direction:      "BUY" or "SELL"
            current_dd_pct: drawdown percentage today (from DrawdownManager)
            floating_pnl:   current floating P&L in account currency
        """
        self._block_reason = ""

        # Kill switch
        if current_dd_pct >= MAX_DD_PCT:
            self._block_reason = f"Kill switch active: {current_dd_pct:.2f}% daily DD"
            return False

        # Floating loss gate
        balance = get_balance()
        if balance > 0:
            floating_loss_pct = abs(min(floating_pnl, 0)) / balance * 100.0
            if floating_loss_pct >= MAX_FLOATING_LOSS_PCT:
                self._block_reason = (
                    f"Floating loss too large: {floating_loss_pct:.2f}% "
                    f"(max {MAX_FLOATING_LOSS_PCT}%)"
                )
                return False

        # Position count checks
        positions = get_open_positions(symbol)
        bot_positions = [p for p in positions if p.magic == MAGIC_NUMBER]

        if len(bot_positions) >= MAX_TOTAL_POSITIONS:
            self._block_reason = (
                f"Max total positions reached: {len(bot_positions)}/{MAX_TOTAL_POSITIONS}"
            )
            return False

        direction_type = 0 if direction == "BUY" else 1
        same_direction = [p for p in bot_positions if p.type == direction_type]

        if len(same_direction) >= MAX_POSITIONS_PER_DIRECTION:
            self._block_reason = (
                f"Max {direction} positions reached: "
                f"{len(same_direction)}/{MAX_POSITIONS_PER_DIRECTION}"
            )
            return False

        return True

    def get_block_reason(self) -> str:
        """Return the reason the last can_open_trade() call returned False."""
        return self._block_reason
