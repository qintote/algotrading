"""Order execution wrappers for MT5."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore

from config import MAGIC_NUMBER, SLIPPAGE, SYMBOL

logger = logging.getLogger(__name__)


def place_order(
    symbol: str,
    order_type: int,
    lot: float,
    price: float,
    sl: float,
    tp: float,
    comment: str = "goldbot",
    magic: int = MAGIC_NUMBER,
) -> Optional[int]:
    """Send a market order and return the ticket number on success.

    Args:
        order_type: mt5.ORDER_TYPE_BUY or mt5.ORDER_TYPE_SELL
        lot:        volume in lots
        price:      current ask (BUY) or bid (SELL)
        sl:         stop-loss price
        tp:         take-profit price

    Returns ticket id or None on failure.
    """
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": round(lot, 2),
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": SLIPPAGE,
        "magic": magic,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    try:
        result = mt5.order_send(request)
    except Exception as exc:
        logger.error("order_send exception: %s", exc)
        return None

    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        retcode = result.retcode if result else "None"
        logger.error(
            "Order failed — retcode %s comment: %s",
            retcode,
            result.comment if result else "",
        )
        return None

    logger.info(
        "Order placed — ticket %d, %s %.2f lots @ %.5f SL=%.5f TP=%.5f",
        result.order,
        "BUY" if order_type == mt5.ORDER_TYPE_BUY else "SELL",
        lot,
        price,
        sl,
        tp,
    )
    return result.order


def close_position(ticket: int, lot: Optional[float] = None) -> bool:
    """Close an open position by ticket, optionally partially.

    If *lot* is None the full position is closed.
    Returns True on success.
    """
    try:
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            logger.warning("No open position found for ticket %d", ticket)
            return False

        pos = positions[0]
        close_lot = round(lot, 2) if lot is not None else round(pos.volume, 2)
        close_type = (
            mt5.ORDER_TYPE_SELL
            if pos.type == mt5.ORDER_TYPE_BUY
            else mt5.ORDER_TYPE_BUY
        )
        tick = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            logger.error("Cannot get tick for %s", pos.symbol)
            return False

        price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": close_lot,
            "type": close_type,
            "position": ticket,
            "price": price,
            "deviation": SLIPPAGE,
            "magic": MAGIC_NUMBER,
            "comment": "goldbot_close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(
                "Close failed ticket %d retcode %s",
                ticket,
                result.retcode if result else "None",
            )
            return False

        logger.info("Closed %.2f lots of ticket %d @ %.5f", close_lot, ticket, price)
        return True

    except Exception as exc:
        logger.error("close_position error ticket %d: %s", ticket, exc)
        return False


def modify_sl_tp(
    ticket: int,
    sl: float,
    tp: float,
) -> bool:
    """Modify the SL and/or TP of an open position.

    Returns True on success.
    """
    try:
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            logger.warning("No position found for ticket %d during modify", ticket)
            return False

        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": ticket,
            "sl": sl,
            "tp": tp,
        }
        result = mt5.order_send(request)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(
                "modify_sl_tp failed ticket %d retcode %s",
                ticket,
                result.retcode if result else "None",
            )
            return False

        logger.info("Modified ticket %d — SL=%.5f TP=%.5f", ticket, sl, tp)
        return True

    except Exception as exc:
        logger.error("modify_sl_tp error ticket %d: %s", ticket, exc)
        return False


def close_all_positions(symbol: str = SYMBOL) -> int:
    """Close every open position for *symbol*.

    Returns the count of successfully closed positions.
    """
    try:
        positions = mt5.positions_get(symbol=symbol)
        if not positions:
            return 0

        closed = 0
        for pos in positions:
            if close_position(pos.ticket):
                closed += 1
        logger.info("Closed %d / %d positions for %s", closed, len(positions), symbol)
        return closed

    except Exception as exc:
        logger.error("close_all_positions error: %s", exc)
        return 0
