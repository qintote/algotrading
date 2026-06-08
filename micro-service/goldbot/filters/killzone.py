"""Kill zone filter — only trade during London and NY sessions (GST)."""

import logging
from datetime import datetime, timezone, timedelta

from regime.session import get_session

logger = logging.getLogger(__name__)

GST = timezone(timedelta(hours=4))

# Kill zones are London + NY + Overlap
_ACTIVE_SESSIONS = {"LONDON", "NY", "OVERLAP"}


def is_kill_zone(dt: datetime = None) -> bool:
    """Return True if the current time is within a trading kill zone.

    Kill zones: London (11:00–19:00 GST), NY (17:00–01:00 GST),
    and the London/NY overlap (17:00–19:00 GST).
    Asia and OFF-hours return False.
    """
    session = get_session(dt)
    in_zone = session in _ACTIVE_SESSIONS
    if not in_zone:
        logger.debug("Outside kill zone — session: %s", session)
    return in_zone


def get_kill_zone_name(dt: datetime = None) -> str:
    """Return the name of the current kill zone, or 'NONE'."""
    session = get_session(dt)
    return session if session in _ACTIVE_SESSIONS else "NONE"
