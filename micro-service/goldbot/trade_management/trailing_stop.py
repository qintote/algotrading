"""ATR-based trailing stop — activates after 1.5R profit."""

import logging

import MetaTrader5 as mt5  # type: ignore

from config import TRAIL_TRIGGER_R, TRAIL_ATR_MULT
from core.execution import modify_sl_tp

logger = logging.getLogger(__name__)


class TrailingStopManager:
    """Manages ATR-based trailing stops for open positions."""

    def __init__(self) -> None:
        self._active: dict[int, float] = {}  # ticket → last trailing SL price

    def should_activate_trail(self, position, atr: float) -> bool:
        """Return True if profit has reached the trail activation threshold.

        Threshold: floating profit >= TRAIL_TRIGGER_R × ATR.
        """
        entry = position.price_open
        current = position.price_current
        direction = position.type

        profit_distance = (current - entry) if direction == 0 else (entry - current)
        trigger_distance = TRAIL_TRIGGER_R * atr

        return profit_distance >= trigger_distance

    def update_trail(
        self,
        position,
        atr: float,
        multiplier: float = TRAIL_ATR_MULT,
    ) -> bool:
        """Update the trailing stop to TRAIL_ATR_MULT × ATR behind current price.

        The SL is only moved forward — never backward.
        Returns True if the SL was modified.
        """
        ticket = position.ticket
        direction = position.type
        current_price = position.price_current
        current_sl = position.sl
        current_tp = position.tp

        if direction == 0:  # BUY: SL trails below price
            new_sl = current_price - (atr * multiplier)
            # Only move SL up, never down
            if ticket in self._active and new_sl <= self._active[ticket]:
                return False
            if new_sl <= (current_sl or 0):
                return False
        else:  # SELL: SL trails above price
            new_sl = current_price + (atr * multiplier)
            # Only move SL down, never up
            if ticket in self._active and new_sl >= self._active[ticket]:
                return False
            if current_sl > 0 and new_sl >= current_sl:
                return False

        if modify_sl_tp(ticket, round(new_sl, 5), current_tp):
            self._active[ticket] = new_sl
            logger.debug(
                "Trail updated — ticket %d new SL=%.5f (price=%.5f ATR=%.5f)",
                ticket, new_sl, current_price, atr,
            )
            return True

        return False

    def is_trailing(self, ticket: int) -> bool:
        """Return True if this ticket has an active trailing stop."""
        return ticket in self._active

    def remove(self, ticket: int) -> None:
        """Remove tracking for a closed position."""
        self._active.pop(ticket, None)
