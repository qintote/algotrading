"""Multi-entry logic: primary entry and scale-in on pullbacks."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from config import (
    MAGIC_NUMBER,
    MAX_SCALE_IN_ENTRIES,
    SCALE_IN_LOT_FRACTION,
    SYMBOL,
)
from core.execution import place_order
from regime.detector import RegimeState
from strategy.fvg import detect_fvg, price_in_fvg
from strategy.orderblock import detect_order_block, price_in_ob

logger = logging.getLogger(__name__)


class EntryManager:
    """Manages primary and scale-in entries for a trading position."""

    def __init__(self) -> None:
        self._entries: dict[int, dict] = {}  # ticket → entry metadata

    def primary_entry(
        self,
        signal: dict,
        lot: float,
        symbol: str = SYMBOL,
    ) -> Optional[int]:
        """Place the primary (first) order based on the generated signal.

        Returns the ticket number, or None on failure.
        """
        direction = signal["signal"]
        if direction not in ("BUY", "SELL"):
            logger.warning("primary_entry called with no-trade signal")
            return None

        order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL

        # Refresh entry price from current market
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error("Cannot get tick for %s", symbol)
            return None

        price = tick.ask if direction == "BUY" else tick.bid

        ticket = place_order(
            symbol=symbol,
            order_type=order_type,
            lot=lot,
            price=price,
            sl=signal["stop"],
            tp=signal["tp2"],
            comment=f"goldbot_{direction}_primary",
        )

        if ticket:
            self._entries[ticket] = {
                "direction": direction,
                "lot": lot,
                "entry": price,
                "signal": signal,
                "scale_in_count": 0,
            }
            logger.info("Primary entry placed — ticket %d, %s %.2f lots", ticket, direction, lot)

        return ticket

    def scale_in(
        self,
        original_ticket: int,
        df_15m,
        regime: RegimeState,
        symbol: str = SYMBOL,
    ) -> Optional[int]:
        """Add a second entry at pullback to OB or FVG zone.

        Conditions:
        - Only if original entry is still open
        - Price has pulled back into OB or FVG
        - Maximum 1 scale-in per original entry
        - Lot = 50% of original

        Returns the new ticket, or None if conditions not met.
        """
        meta = self._entries.get(original_ticket)
        if meta is None:
            logger.debug("scale_in: original ticket %d not found in entry registry", original_ticket)
            return None

        if meta["scale_in_count"] >= MAX_SCALE_IN_ENTRIES - 1:
            logger.debug("scale_in: max entries reached for ticket %d", original_ticket)
            return None

        # Verify original position is still open
        positions = mt5.positions_get(ticket=original_ticket)
        if not positions:
            logger.debug("scale_in: original position %d already closed", original_ticket)
            self._entries.pop(original_ticket, None)
            return None

        direction = meta["direction"]

        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return None
        current_price = tick.ask if direction == "BUY" else tick.bid

        fvg = detect_fvg(df_15m)
        ob = detect_order_block(df_15m)

        in_fvg = price_in_fvg(current_price, fvg)
        in_ob = price_in_ob(current_price, ob)

        if not (in_fvg or in_ob):
            return None

        scale_lot = round(meta["lot"] * SCALE_IN_LOT_FRACTION, 2)
        scale_lot = max(scale_lot, 0.01)

        order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL
        signal = meta["signal"]

        ticket = place_order(
            symbol=symbol,
            order_type=order_type,
            lot=scale_lot,
            price=current_price,
            sl=signal["stop"],
            tp=signal["tp2"],
            comment=f"goldbot_{direction}_scalein",
        )

        if ticket:
            meta["scale_in_count"] += 1
            self._entries[ticket] = {
                "direction": direction,
                "lot": scale_lot,
                "entry": current_price,
                "signal": signal,
                "scale_in_count": 0,
                "parent_ticket": original_ticket,
            }
            zone = "FVG" if in_fvg else "OB"
            logger.info(
                "Scale-in placed — ticket %d, %s %.2f lots at %s",
                ticket, direction, scale_lot, zone,
            )

        return ticket

    def get_average_entry(self, tickets: list[int]) -> float:
        """Return the volume-weighted average entry price across tickets."""
        total_value = 0.0
        total_lots = 0.0

        for ticket in tickets:
            meta = self._entries.get(ticket)
            if meta:
                total_value += meta["entry"] * meta["lot"]
                total_lots += meta["lot"]

        return total_value / total_lots if total_lots > 0 else 0.0

    def remove_entry(self, ticket: int) -> None:
        """Remove a closed position from the registry."""
        self._entries.pop(ticket, None)
