"""Session-based regime detection (Dubai GST = GMT+4)."""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from config import (
    ASIA_START_HOUR,
    ASIA_END_HOUR,
    LONDON_START_HOUR,
    LONDON_END_HOUR,
    NY_START_HOUR,
    NY_END_HOUR,
    OVERLAP_START_HOUR,
    OVERLAP_END_HOUR,
)

logger = logging.getLogger(__name__)

GST = timezone(timedelta(hours=4))


@dataclass
class SessionRegime:
    """Full session context for the current moment."""

    session: str
    trade_allowed: bool
    preferred_direction: str  # "TREND_FOLLOW" / "RANGE" / "BREAKOUT"
    sl_multiplier: float
    tp_multiplier: float
    lot_multiplier: float


def _gst_now() -> datetime:
    """Return the current time in GST (GMT+4)."""
    return datetime.now(tz=GST)


def get_session(dt: Optional[datetime] = None) -> str:
    """Return the current trading session name.

    Sessions (GST = GMT+4):
        ASIA     03:00–11:00
        LONDON   11:00–19:00
        NY       17:00–01:00 (next day)
        OVERLAP  17:00–19:00 (London/NY crossover, subset of both)
        OFF      all other times

    When sessions overlap (17:00–19:00), OVERLAP takes priority.
    """
    if dt is None:
        dt = _gst_now()

    hour = dt.hour + dt.minute / 60.0

    if OVERLAP_START_HOUR <= hour < OVERLAP_END_HOUR:
        return "OVERLAP"
    if LONDON_START_HOUR <= hour < LONDON_END_HOUR:
        return "LONDON"
    if NY_START_HOUR <= hour or hour < (NY_END_HOUR - 24):
        # NY runs from 17:00 to 01:00 next day
        return "NY"
    if ASIA_START_HOUR <= hour < ASIA_END_HOUR:
        return "ASIA"
    return "OFF"


def get_session_regime(dt: Optional[datetime] = None) -> SessionRegime:
    """Return a SessionRegime with strategy parameters for the current session."""
    session = get_session(dt)

    if session == "LONDON":
        return SessionRegime(
            session=session,
            trade_allowed=True,
            preferred_direction="TREND_FOLLOW",
            sl_multiplier=1.5,
            tp_multiplier=2.0,
            lot_multiplier=1.0,
        )
    if session == "OVERLAP":
        return SessionRegime(
            session=session,
            trade_allowed=True,
            preferred_direction="TREND_FOLLOW",
            sl_multiplier=1.5,
            tp_multiplier=2.0,
            lot_multiplier=1.1,  # slightly larger during peak volume
        )
    if session == "NY":
        return SessionRegime(
            session=session,
            trade_allowed=True,
            preferred_direction="BREAKOUT",
            sl_multiplier=1.75,
            tp_multiplier=2.0,
            lot_multiplier=0.9,
        )
    if session == "ASIA":
        return SessionRegime(
            session=session,
            trade_allowed=False,
            preferred_direction="RANGE",
            sl_multiplier=1.0,
            tp_multiplier=1.0,
            lot_multiplier=0.5,
        )
    # OFF hours
    return SessionRegime(
        session=session,
        trade_allowed=False,
        preferred_direction="RANGE",
        sl_multiplier=1.0,
        tp_multiplier=1.0,
        lot_multiplier=0.0,
    )
