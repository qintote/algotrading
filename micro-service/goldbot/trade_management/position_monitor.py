"""Master position monitor — runs every 30 seconds on all open positions."""

import logging
from typing import Optional

import pandas as pd

from config import SYMBOL, MAGIC_NUMBER
from core.account import get_open_positions, get_floating_pnl
from trade_management.exit_manager import ExitManager
from trade_management.breakeven import BreakevenManager
from trade_management.trailing_stop import TrailingStopManager
from trade_management.reversal_detector import ReversalDetector
from trade_management.entry_manager import EntryManager
from logger.trade_log import TradeLogger

logger = logging.getLogger(__name__)


class PositionMonitor:
    """Orchestrates all position management sub-systems."""

    def __init__(
        self,
        entry_mgr: EntryManager,
        exit_mgr: ExitManager,
        be_mgr: BreakevenManager,
        trail_mgr: TrailingStopManager,
        reversal_detector: ReversalDetector,
        trade_logger: TradeLogger,
    ) -> None:
        self._entry_mgr = entry_mgr
        self._exit_mgr = exit_mgr
        self._be_mgr = be_mgr
        self._trail_mgr = trail_mgr
        self._reversal = reversal_detector
        self._trade_logger = trade_logger

    def monitor_all(
        self,
        symbol: str,
        df_15m: pd.DataFrame,
        df_1h: pd.DataFrame,
        atr: float,
    ) -> None:
        """Main monitoring loop — call every FAST_LOOP_SECONDS.

        For each open position this bot manages:
        1. Check reversal → emergency exit if STRONG
        2. Check breakeven → move SL if at 1R profit
        3. Check trailing → update ATR trail if at 1.5R profit
        4. Check TP1 → partial close 50% if hit
        5. Check TP2 → log full close if MT5 auto-closed it
        6. Update trade log with current state
        7. Force-close positions Friday before market close
        """
        positions = get_open_positions(symbol)
        if not positions:
            return

        for pos in positions:
            if pos.magic != MAGIC_NUMBER:
                continue

            ticket = pos.ticket
            try:
                self._process_position(pos, df_15m, df_1h, atr)
            except Exception as exc:
                logger.error("Error monitoring ticket %d: %s", ticket, exc)

    def _process_position(self, pos, df_15m, df_1h, atr: float) -> None:
        """Run all checks for a single position."""
        ticket = pos.ticket

        # 1. Weekend force-close
        if self._exit_mgr.force_close_end_of_session(pos):
            self._cleanup(ticket)
            return

        # 2. Reversal detection
        reversal = self._reversal.check_reversal(pos, df_15m, df_1h)
        if reversal["reversal_detected"]:
            acted = self._reversal.handle_reversal(pos, reversal, atr)
            if acted and reversal["strength"] == "STRONG":
                self._cleanup(ticket)
                return

        # 3. Breakeven
        if self._be_mgr.should_move_to_be(pos, atr):
            self._be_mgr.move_to_breakeven(
                ticket=ticket,
                entry_price=pos.price_open,
                direction=pos.type,
                tp=pos.tp,
            )

        # 4. Trailing stop
        if self._trail_mgr.should_activate_trail(pos, atr):
            self._trail_mgr.update_trail(pos, atr)

        # 5. TP1 partial close
        self._exit_mgr.check_tp1(pos)

        # 6. TP2 / SL detection (position may have auto-closed)
        self._exit_mgr.check_tp2(pos)

        # 7. Log update
        self._trade_logger.update_position_status(pos)

    def _cleanup(self, ticket: int) -> None:
        """Remove closed position from all manager registries."""
        self._entry_mgr.remove_entry(ticket)
        self._be_mgr.remove(ticket)
        self._trail_mgr.remove(ticket)

    def get_total_floating_pnl(self, symbol: Optional[str] = None) -> float:
        """Return sum of floating P&L across all open positions."""
        return get_floating_pnl(symbol)

    def get_position_summary(self, symbol: str = SYMBOL) -> str:
        """Return a formatted summary string for Telegram/logging."""
        positions = get_open_positions(symbol)
        if not positions:
            return "📊 No open positions"

        lines = [f"📊 Open positions ({len(positions)}):"]
        for pos in positions:
            if pos.magic != MAGIC_NUMBER:
                continue
            direction = "BUY" if pos.type == 0 else "SELL"
            pnl_sign = "+" if pos.profit >= 0 else ""
            lines.append(
                f"  #{pos.ticket} {direction} {pos.volume:.2f}L "
                f"@ {pos.price_open:.2f} | {pnl_sign}{pos.profit:.2f}"
            )

        total_pnl = sum(p.profit for p in positions if p.magic == MAGIC_NUMBER)
        pnl_sign = "+" if total_pnl >= 0 else ""
        lines.append(f"  Total P&L: {pnl_sign}{total_pnl:.2f}")
        return "\n".join(lines)
