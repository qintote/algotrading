"""MT5 connection management with auto-reconnect."""

import logging
import time
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from config import (
    MT5_LOGIN,
    MT5_PASSWORD,
    MT5_SERVER,
    SYMBOL,
    SYMBOL_FALLBACK,
    MAX_RECONNECT_ATTEMPTS,
    RECONNECT_DELAY_SECONDS,
)

logger = logging.getLogger(__name__)


def connect() -> bool:
    """Initialize and log in to the MT5 terminal.

    Returns True on success, False on failure.
    """
    if not mt5.initialize(login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
        logger.error("MT5 initialize() failed: %s", mt5.last_error())
        return False

    account = mt5.account_info()
    if account is None:
        logger.error("Cannot retrieve account info: %s", mt5.last_error())
        mt5.shutdown()
        return False

    logger.info(
        "MT5 connected — account %d, balance %.2f %s",
        account.login,
        account.balance,
        account.currency,
    )
    return True


def disconnect() -> None:
    """Cleanly shut down the MT5 connection."""
    mt5.shutdown()
    logger.info("MT5 connection closed.")


def reconnect(attempts: int = MAX_RECONNECT_ATTEMPTS) -> bool:
    """Attempt to reconnect to MT5 up to *attempts* times.

    Returns True if reconnection succeeds, False otherwise.
    """
    disconnect()
    for attempt in range(1, attempts + 1):
        logger.warning("Reconnect attempt %d / %d …", attempt, attempts)
        time.sleep(RECONNECT_DELAY_SECONDS)
        if connect():
            logger.info("Reconnected successfully on attempt %d.", attempt)
            return True
    logger.error("All %d reconnect attempts failed.", attempts)
    return False


def get_active_symbol() -> Optional[str]:
    """Return the tradeable symbol name (handles broker suffix variants).

    Tries SYMBOL first, then SYMBOL_FALLBACK.
    Returns None if neither exists in the broker's symbol list.
    """
    for candidate in (SYMBOL, SYMBOL_FALLBACK):
        info = mt5.symbol_info(candidate)
        if info is not None and info.visible:
            return candidate
        # Try to enable the symbol in Market Watch
        if info is not None:
            mt5.symbol_select(candidate, True)
            info = mt5.symbol_info(candidate)
            if info is not None and info.visible:
                logger.info("Enabled %s in Market Watch.", candidate)
                return candidate
    logger.error(
        "Neither %s nor %s found on broker. Check symbol name.", SYMBOL, SYMBOL_FALLBACK
    )
    return None


def is_connected() -> bool:
    """Return True if the MT5 terminal is responsive."""
    return mt5.terminal_info() is not None
