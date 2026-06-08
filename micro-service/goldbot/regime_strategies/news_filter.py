"""News event filter — blocks/reduces trades around high-impact events."""

import logging
from typing import Optional

from regime.macro import is_news_blackout, get_upcoming_news, get_next_news_event
from alerts.telegram import send_message

logger = logging.getLogger(__name__)


def should_block_trade() -> tuple[bool, str]:
    """Return (blocked, reason) for a potential new trade.

    Blocks all new entries during the pre/post-news blackout window.
    """
    if is_news_blackout():
        next_event = get_next_news_event()
        event_name = next_event.get("title", "Unknown") if next_event else "Unknown"
        reason = f"News blackout: {event_name}"
        logger.warning("Trade blocked — %s", reason)
        return True, reason

    return False, ""


def warn_upcoming_news(minutes_ahead: int = 60) -> Optional[str]:
    """Send a Telegram warning if a high-impact event is within *minutes_ahead* minutes.

    Returns the warning message, or None if no event is imminent.
    """
    events = get_upcoming_news(minutes_ahead)
    if not events:
        return None

    event = events[0]
    name = event.get("title", "Unknown event")
    event_time = event.get("_parsed_time", "Unknown time")
    currency = event.get("currency", "")
    msg = f"⚠️ High-impact news in <{minutes_ahead}min: {name} ({currency}) @ {event_time}"

    logger.warning(msg)
    send_message(msg)
    return msg


def tighten_stops_for_news(positions: list, atr: float) -> list[int]:
    """Tighten SL to 0.5× ATR for all open positions before a news event.

    Returns list of ticket IDs that were modified.
    Caller must pass a list of MT5 position objects.
    """
    from core.execution import modify_sl_tp

    modified = []
    for pos in positions:
        direction = pos.type  # 0 = BUY, 1 = SELL
        current_price = pos.price_current

        if direction == 0:  # BUY
            new_sl = current_price - (atr * 0.5)
            new_sl = max(new_sl, pos.sl)  # never loosen SL
        else:  # SELL
            new_sl = current_price + (atr * 0.5)
            new_sl = min(new_sl, pos.sl) if pos.sl > 0 else new_sl

        if modify_sl_tp(pos.ticket, new_sl, pos.tp):
            modified.append(pos.ticket)
            logger.info("Tightened SL for ticket %d before news event", pos.ticket)

    return modified
