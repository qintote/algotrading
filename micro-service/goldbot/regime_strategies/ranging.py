"""Strategy logic when the market is ranging (ADX < 20)."""

import logging

import numpy as np
import pandas as pd

from regime.detector import RegimeState
from strategy.structure import detect_choch

logger = logging.getLogger(__name__)


def _get_range_bounds(df: pd.DataFrame, lookback: int = 50) -> tuple[float, float]:
    """Return (range_high, range_low) over the last *lookback* bars."""
    window = df.iloc[-lookback:]
    return float(window["high"].max()), float(window["low"].min())


def get_ranging_entry(
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> dict:
    """Return a mean-reversion entry setup for a ranging market.

    In ranging markets we:
    - Fade extremes — BUY near range low, SELL near range high
    - Use tight TP (1R) to capture quick mean-reversion moves
    - Require CHoCH for confirmation
    - Avoid if price is in middle 40% of the range

    Returns dict with keys: direction, entry_type, entry_price, notes.
    """
    result = {
        "direction": "NONE",
        "entry_type": "NONE",
        "entry_price": 0.0,
        "notes": "",
    }

    range_high, range_low = _get_range_bounds(df_1h)
    range_size = range_high - range_low

    if range_size <= 0:
        return result

    last_close = float(df_15m["close"].iloc[-1])
    choch = detect_choch(df_15m)

    # Relative position in range (0 = low, 1 = high)
    pos_in_range = (last_close - range_low) / range_size

    # Buy near range low (bottom 20%), sell near range high (top 20%)
    if pos_in_range <= 0.20 and choch["choch_bull"]:
        result.update(
            {
                "direction": "BUY",
                "entry_type": "RANGE_LOW",
                "entry_price": last_close,
                "notes": f"Range low fade + CHoCH bull (pos={pos_in_range:.2f})",
            }
        )
    elif pos_in_range >= 0.80 and choch["choch_bear"]:
        result.update(
            {
                "direction": "SELL",
                "entry_type": "RANGE_HIGH",
                "entry_price": last_close,
                "notes": f"Range high fade + CHoCH bear (pos={pos_in_range:.2f})",
            }
        )
    else:
        result["notes"] = f"Mid-range ({pos_in_range:.2f}) — no setup"

    logger.debug("Ranging strategy: %s (%s)", result["direction"], result["notes"])
    return result
