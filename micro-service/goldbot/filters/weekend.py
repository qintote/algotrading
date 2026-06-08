"""Weekend and market-closed filter."""

import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

GST = timezone(timedelta(hours=4))

# Market closed: Friday 23:00 GST to Sunday 03:00 GST
_MARKET_CLOSE_FRIDAY_HOUR = 23
_MARKET_OPEN_SUNDAY_HOUR = 3


def is_weekend() -> bool:
    """Return True if the forex market is currently closed (weekend).

    Closed window: Friday 23:00 GST → Sunday 03:00 GST
    """
    now = datetime.now(tz=GST)
    weekday = now.weekday()  # 0=Mon … 4=Fri, 5=Sat, 6=Sun

    # Full Saturday
    if weekday == 5:
        logger.debug("Weekend — Saturday")
        return True

    # Friday after 23:00
    if weekday == 4 and now.hour >= _MARKET_CLOSE_FRIDAY_HOUR:
        logger.debug("Weekend — Friday post-close")
        return True

    # Sunday before 03:00
    if weekday == 6 and now.hour < _MARKET_OPEN_SUNDAY_HOUR:
        logger.debug("Weekend — Sunday pre-open")
        return True

    return False


def is_market_open() -> bool:
    """Return True if the forex market is currently open."""
    return not is_weekend()
