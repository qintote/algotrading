"""Base lot size calculation using fixed-fractional risk."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from config import SYMBOL
from core.account import get_balance

logger = logging.getLogger(__name__)


def calculate_lot_size(
    symbol: str,
    stop_distance_price: float,
    risk_pct: float,
    account_balance: Optional[float] = None,
) -> float:
    """Calculate the appropriate lot size for a given trade.

    Args:
        symbol:               Trading symbol (e.g. "XAUUSD")
        stop_distance_price:  Distance from entry to SL in price terms
        risk_pct:             Percentage of account to risk (e.g. 1.5)
        account_balance:      Override; fetched live if None

    Returns the lot size rounded to 2 decimal places (min 0.01).
    """
    if account_balance is None:
        account_balance = get_balance()

    if account_balance <= 0 or stop_distance_price <= 0:
        logger.warning("Invalid inputs: balance=%.2f, stop_distance=%.5f", account_balance, stop_distance_price)
        return 0.01

    try:
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            logger.error("Cannot get symbol info for %s", symbol)
            return 0.01

        # Pip value per lot in account currency
        # For XAUUSD: tick_value is value of one tick (0.01 points) per lot
        tick_value = symbol_info.trade_tick_value
        tick_size = symbol_info.trade_tick_size

        if tick_size == 0:
            return 0.01

        risk_amount = account_balance * (risk_pct / 100.0)
        # value_per_point = tick_value / tick_size
        # loss_per_lot = stop_distance_price * value_per_point
        value_per_point = tick_value / tick_size
        loss_per_lot = stop_distance_price * value_per_point

        if loss_per_lot <= 0:
            return 0.01

        lot = risk_amount / loss_per_lot

        # Enforce broker's min/max lot size
        min_lot = symbol_info.volume_min
        max_lot = symbol_info.volume_max
        lot_step = symbol_info.volume_step

        # Round to nearest lot_step
        lot = max(min_lot, min(max_lot, lot))
        lot = round(round(lot / lot_step) * lot_step, 2)
        lot = max(lot, 0.01)

        logger.debug(
            "Lot calc: balance=%.2f risk=%.1f%% stop=%.5f → %.2f lots",
            account_balance, risk_pct, stop_distance_price, lot,
        )
        return lot

    except Exception as exc:
        logger.error("calculate_lot_size error: %s", exc)
        return 0.01
