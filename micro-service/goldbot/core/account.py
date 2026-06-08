"""Account information helpers."""

import logging
from dataclasses import dataclass
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

logger = logging.getLogger(__name__)


@dataclass
class AccountSnapshot:
    """Point-in-time snapshot of account state."""

    balance: float
    equity: float
    margin: float
    free_margin: float
    margin_level: float
    currency: str
    login: int
    floating_pnl: float


def get_account_snapshot() -> Optional[AccountSnapshot]:
    """Return a fresh AccountSnapshot, or None on MT5 error."""
    try:
        info = mt5.account_info()
        if info is None:
            logger.error("account_info() returned None: %s", mt5.last_error())
            return None

        return AccountSnapshot(
            balance=info.balance,
            equity=info.equity,
            margin=info.margin,
            free_margin=info.margin_free,
            margin_level=info.margin_level,
            currency=info.currency,
            login=info.login,
            floating_pnl=info.equity - info.balance,
        )
    except Exception as exc:
        logger.error("get_account_snapshot error: %s", exc)
        return None


def get_balance() -> float:
    """Return current account balance, or 0.0 on error."""
    snap = get_account_snapshot()
    return snap.balance if snap else 0.0


def get_equity() -> float:
    """Return current equity, or 0.0 on error."""
    snap = get_account_snapshot()
    return snap.equity if snap else 0.0


def get_floating_pnl(symbol: Optional[str] = None) -> float:
    """Return sum of floating P&L for open positions.

    If *symbol* is provided, filters to that symbol only.
    """
    try:
        positions = (
            mt5.positions_get(symbol=symbol)
            if symbol
            else mt5.positions_get()
        )
        if not positions:
            return 0.0
        return sum(p.profit for p in positions)
    except Exception as exc:
        logger.error("get_floating_pnl error: %s", exc)
        return 0.0


def get_open_positions(symbol: Optional[str] = None) -> list:
    """Return list of open MT5 position objects."""
    try:
        positions = (
            mt5.positions_get(symbol=symbol)
            if symbol
            else mt5.positions_get()
        )
        return list(positions) if positions else []
    except Exception as exc:
        logger.error("get_open_positions error: %s", exc)
        return []
