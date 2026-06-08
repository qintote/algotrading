"""Partial and full exit management."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from core.execution import close_position, modify_sl_tp
from alerts.telegram import send_message

logger = logging.getLogger(__name__)


class ExitManager:
    """Handles TP1 partial close, TP2 full close, and SL events."""

    def __init__(self) -> None:
        self._tp1_closed: set[int] = set()  # tickets that already hit TP1

    def check_tp1(self, position) -> bool:
        """Close 50% and move to breakeven if price has reached TP1.

        Returns True if the partial close was executed.
        """
        ticket = position.ticket
        if ticket in self._tp1_closed:
            return False

        tp1 = self._get_tp1(position)
        if tp1 is None:
            return False

        current_price = position.price_current
        direction = position.type  # 0=BUY, 1=SELL

        hit_tp1 = (
            (direction == 0 and current_price >= tp1)
            or (direction == 1 and current_price <= tp1)
        )

        if not hit_tp1:
            return False

        half_lot = round(position.volume / 2, 2)
        half_lot = max(half_lot, 0.01)

        if close_position(ticket, half_lot):
            self._tp1_closed.add(ticket)
            # Move SL to breakeven
            entry = position.price_open
            buffer = 0.5  # 50¢ buffer for XAUUSD
            new_sl = (entry + buffer) if direction == 0 else (entry - buffer)
            modify_sl_tp(ticket, new_sl, position.tp)

            msg = f"🎯 TP1 Hit — ticket {ticket} 50% closed, running to TP2"
            logger.info(msg)
            send_message(msg)
            return True

        return False

    def check_tp2(self, position) -> bool:
        """Close the full remaining position at TP2.

        Returns True if the close was executed.
        """
        ticket = position.ticket
        current_price = position.price_current
        tp = position.tp  # TP2 stored as the position's TP field
        direction = position.type

        hit_tp2 = (
            (direction == 0 and current_price >= tp and tp > 0)
            or (direction == 1 and current_price <= tp and tp > 0)
        )

        if not hit_tp2:
            return False

        # MT5 auto-closes at TP — log and clean up
        msg = f"✅ TP2 Hit — ticket {ticket} full position closed"
        logger.info(msg)
        send_message(msg)
        self._tp1_closed.discard(ticket)
        return True

    def check_sl(self, position) -> bool:
        """Detect if SL was hit (MT5 auto-closes, we just log and clean up).

        Returns True if the position was stopped out.
        """
        # MT5 closes position automatically at SL — detect by checking if
        # the position no longer exists
        positions = mt5.positions_get(ticket=position.ticket)
        if positions:
            return False  # still open

        msg = f"❌ SL Hit — ticket {position.ticket}"
        logger.info(msg)
        send_message(msg)
        self._tp1_closed.discard(position.ticket)
        return True

    def force_close_end_of_session(self, position) -> bool:
        """Force-close a position before market close on Friday.

        Returns True if closed.
        """
        from datetime import datetime, timezone, timedelta

        now = datetime.now(tz=timezone(timedelta(hours=4)))  # GST
        is_friday = now.weekday() == 4
        market_close_hour = 23  # 23:00 GST Friday

        if not (is_friday and now.hour >= market_close_hour):
            return False

        if close_position(position.ticket):
            msg = f"🔒 Weekend close — ticket {position.ticket} force-closed"
            logger.info(msg)
            send_message(msg)
            return True

        return False

    def _get_tp1(self, position) -> Optional[float]:
        """Infer TP1 (1R from entry) from position metadata.

        MT5 doesn't store TP1 separately, so we compute it from entry + sl.
        """
        entry = position.price_open
        sl = position.sl
        direction = position.type

        if sl == 0:
            return None

        risk = abs(entry - sl)
        if direction == 0:  # BUY
            return entry + risk
        else:  # SELL
            return entry - risk

    def mark_tp1_closed(self, ticket: int) -> None:
        """Externally mark a ticket as having hit TP1."""
        self._tp1_closed.add(ticket)

    def is_tp1_closed(self, ticket: int) -> bool:
        """Return True if TP1 has already been triggered for this ticket."""
        return ticket in self._tp1_closed
