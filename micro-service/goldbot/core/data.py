"""OHLCV data fetching from MT5."""

import logging
from typing import Optional

import MetaTrader5 as mt5  # type: ignore
import pandas as pd

from config import BARS

logger = logging.getLogger(__name__)


def fetch_ohlcv(
    symbol: str,
    timeframe: int,
    bars: int = BARS,
) -> Optional[pd.DataFrame]:
    """Fetch OHLCV bars from MT5 and return a tidy DataFrame.

    Columns: open, high, low, close, tick_volume, time (index).
    Returns None on error.
    """
    try:
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
        if rates is None or len(rates) == 0:
            logger.warning(
                "No data returned for %s tf=%d: %s", symbol, timeframe, mt5.last_error()
            )
            return None

        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df.set_index("time", inplace=True)
        df.rename(
            columns={
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "tick_volume": "volume",
            },
            inplace=True,
        )
        df = df[["open", "high", "low", "close", "volume"]].copy()
        df = df.astype(
            {"open": float, "high": float, "low": float, "close": float, "volume": float}
        )
        logger.debug("Fetched %d bars for %s tf=%d", len(df), symbol, timeframe)
        return df

    except Exception as exc:
        logger.error("fetch_ohlcv error for %s tf=%d: %s", symbol, timeframe, exc)
        return None


def get_current_price(symbol: str) -> Optional[tuple[float, float]]:
    """Return (bid, ask) for *symbol*, or None on error."""
    try:
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.warning("No tick data for %s", symbol)
            return None
        return tick.bid, tick.ask
    except Exception as exc:
        logger.error("get_current_price error: %s", exc)
        return None
