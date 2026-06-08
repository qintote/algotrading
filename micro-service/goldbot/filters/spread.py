"""Spread filter — block entry if spread is too wide."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from config import MAX_SPREAD

logger = logging.getLogger(__name__)


def get_current_spread(symbol: str) -> float:
    """Return the current spread for *symbol* in points.

    Returns 9999.0 if tick data is unavailable (safe fail — blocks trade).
    """
    try:
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.warning("Cannot get tick for spread check on %s", symbol)
            return 9999.0

        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            return 9999.0

        # Spread in points = (ask - bid) / point
        point = symbol_info.point
        if point == 0:
            return 9999.0

        spread = (tick.ask - tick.bid) / point
        logger.debug("%s spread: %.1f points", symbol, spread)
        return spread

    except Exception as exc:
        logger.error("get_current_spread error: %s", exc)
        return 9999.0


def is_spread_acceptable(symbol: str, max_spread: int = MAX_SPREAD) -> bool:
    """Return True if the current spread is within acceptable limits.

    XAUUSD normal spread on Exness: ~20–35 points.
    Block if > 50 points (news spike or low liquidity).
    """
    spread = get_current_spread(symbol)
    acceptable = spread <= max_spread

    if not acceptable:
        logger.warning(
            "Spread too wide: %.1f points (max=%d) — trade blocked",
            spread, max_spread,
        )

    return acceptable
