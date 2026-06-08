"""High-impact news detection via ForexFactory calendar."""

import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

import requests

from config import (
    NEWS_BLACKOUT_BEFORE_MIN,
    NEWS_BLACKOUT_AFTER_MIN,
    NEWS_CACHE_FILE,
    NEWS_CALENDAR_URL,
    HIGH_IMPACT_KEYWORDS,
)

logger = logging.getLogger(__name__)

_CACHE_PATH = Path(NEWS_CACHE_FILE)
_CACHE_TTL_HOURS = 6  # Refresh calendar every 6 hours

_GOLD_CURRENCIES = {"USD", "XAU"}


def fetch_news_calendar() -> list[dict]:
    """Download this week's ForexFactory calendar and cache it locally.

    Returns the list of event dicts. Falls back to cached data on error.
    """
    now = datetime.now(tz=timezone.utc)

    # Use cache if fresh
    if _CACHE_PATH.exists():
        try:
            cached = json.loads(_CACHE_PATH.read_text())
            fetched_at_str = cached.get("_fetched_at")
            if fetched_at_str:
                fetched_at = datetime.fromisoformat(fetched_at_str)
                if (now - fetched_at).total_seconds() < _CACHE_TTL_HOURS * 3600:
                    return cached.get("events", [])
        except Exception as exc:
            logger.warning("Cache read error: %s — re-fetching", exc)

    try:
        resp = requests.get(NEWS_CALENDAR_URL, timeout=10)
        resp.raise_for_status()
        events: list[dict] = resp.json()

        payload = {"_fetched_at": now.isoformat(), "events": events}
        _CACHE_PATH.write_text(json.dumps(payload, indent=2))
        logger.info("Fetched %d calendar events from ForexFactory", len(events))
        return events

    except Exception as exc:
        logger.error("Failed to fetch news calendar: %s", exc)
        if _CACHE_PATH.exists():
            try:
                cached = json.loads(_CACHE_PATH.read_text())
                return cached.get("events", [])
            except Exception:
                pass
        return []


def _is_high_impact_gold_event(event: dict) -> bool:
    """Return True if the event is high-impact and affects USD or XAU."""
    if event.get("impact", "").upper() not in ("HIGH", "3"):
        return False
    currency = event.get("currency", "").upper()
    if currency not in _GOLD_CURRENCIES:
        return False
    title = event.get("title", "")
    return any(kw.lower() in title.lower() for kw in HIGH_IMPACT_KEYWORDS)


def _parse_event_time(event: dict) -> Optional[datetime]:
    """Parse the event datetime into UTC-aware datetime."""
    date_str = event.get("date", "")
    time_str = event.get("time", "")
    if not date_str:
        return None
    try:
        combined = f"{date_str} {time_str}".strip()
        dt = datetime.strptime(combined, "%Y-%m-%dT%H:%M:%S%z")
        return dt.astimezone(timezone.utc)
    except ValueError:
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc)
        except Exception:
            return None


def get_upcoming_news(minutes_ahead: int = 60) -> list[dict]:
    """Return high-impact USD/XAU events within the next *minutes_ahead* minutes."""
    events = fetch_news_calendar()
    now = datetime.now(tz=timezone.utc)
    cutoff = now + timedelta(minutes=minutes_ahead)

    upcoming = []
    for ev in events:
        if not _is_high_impact_gold_event(ev):
            continue
        event_time = _parse_event_time(ev)
        if event_time is None:
            continue
        if now <= event_time <= cutoff:
            upcoming.append({**ev, "_parsed_time": event_time.isoformat()})

    return upcoming


def is_news_blackout() -> bool:
    """Return True if we are within the pre/post-news trading blackout window."""
    events = fetch_news_calendar()
    now = datetime.now(tz=timezone.utc)

    for ev in events:
        if not _is_high_impact_gold_event(ev):
            continue
        event_time = _parse_event_time(ev)
        if event_time is None:
            continue

        delta_minutes = (event_time - now).total_seconds() / 60.0

        pre_blackout = 0 < delta_minutes <= NEWS_BLACKOUT_BEFORE_MIN
        post_blackout = -NEWS_BLACKOUT_AFTER_MIN <= delta_minutes <= 0

        if pre_blackout or post_blackout:
            logger.info(
                "News blackout active: %s in %.0f min",
                ev.get("title", "Unknown"),
                delta_minutes,
            )
            return True

    return False


def get_next_news_event() -> Optional[dict]:
    """Return the soonest upcoming high-impact USD/XAU event, or None."""
    upcoming = get_upcoming_news(minutes_ahead=1440)  # look 24h ahead
    if not upcoming:
        return None
    return min(upcoming, key=lambda e: e["_parsed_time"])
