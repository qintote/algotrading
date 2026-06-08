"""Move stop-loss to breakeven after 1R profit."""

import logging

from config import BREAKEVEN_TRIGGER_R, BREAKEVEN_BUFFER_POINTS
from core.execution import modify_sl_tp

logger = logging.getLogger(__name__)


class BreakevenManager:
    """Manages breakeven stop moves for open positions."""

    def __init__(self) -> None:
        self._moved: set[int] = set()  # tickets already moved to BE

    def should_move_to_be(self, position, atr: float) -> bool:
        """Return True if the position has reached the breakeven trigger.

        Trigger: floating profit >= BREAKEVEN_TRIGGER_R × ATR.
        """
        if position.ticket in self._moved:
            return False

        entry = position.price_open
        current = position.price_current
        direction = position.type  # 0=BUY, 1=SELL

        profit_distance = (current - entry) if direction == 0 else (entry - current)
        trigger_distance = BREAKEVEN_TRIGGER_R * atr

        return profit_distance >= trigger_distance

    def move_to_breakeven(
        self,
        ticket: int,
        entry_price: float,
        direction: int,
        buffer_points: int = BREAKEVEN_BUFFER_POINTS,
        tp: float = 0.0,
    ) -> bool:
        """Shift the SL to entry + small buffer to lock in profit.

        Args:
            direction: 0 = BUY, 1 = SELL
            buffer_points: how many points above/below entry for the new SL

        Returns True on success.
        """
        if ticket in self._moved:
            return False

        # Convert points to price (1 point = 0.1 for XAUUSD typically)
        buffer_price = buffer_points * 0.1

        new_sl = (
            entry_price + buffer_price
            if direction == 0
            else entry_price - buffer_price
        )

        if modify_sl_tp(ticket, new_sl, tp):
            self._moved.add(ticket)
            logger.info(
                "Moved ticket %d to breakeven — new SL=%.5f (entry=%.5f)",
                ticket, new_sl, entry_price,
            )
            return True

        return False

    def is_at_breakeven(self, position) -> bool:
        """Return True if this position has already been moved to breakeven."""
        return position.ticket in self._moved

    def remove(self, ticket: int) -> None:
        """Remove tracking for a closed position."""
        self._moved.discard(ticket)
