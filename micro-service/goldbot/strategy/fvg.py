"""Fair Value Gap (FVG) detection."""

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


def detect_fvg(df: pd.DataFrame, lookback: int = 50) -> dict:
    """Detect the most recent unfilled Fair Value Gap.

    A bullish FVG exists when: low[i+1] > high[i-1]
    A bearish FVG exists when: high[i+1] < low[i-1]

    The gap is the unfilled space between candle i-1 and candle i+1.

    Returns:
        {
            "bull_fvg": bool,
            "bear_fvg": bool,
            "fvg_top": float,       # upper boundary
            "fvg_bottom": float,    # lower boundary
            "fvg_mid": float,       # midpoint of the gap
            "index": int,           # bar index of the middle candle
        }
    """
    result = {
        "bull_fvg": False,
        "bear_fvg": False,
        "fvg_top": 0.0,
        "fvg_bottom": 0.0,
        "fvg_mid": 0.0,
        "index": -1,
    }

    check_range = min(lookback, len(df) - 2)

    # Search from most recent backwards to find the latest FVG
    for i in range(len(df) - 2, max(1, len(df) - check_range - 2), -1):
        high_prev = df["high"].iloc[i - 1]
        low_prev = df["low"].iloc[i - 1]
        high_next = df["high"].iloc[i + 1]
        low_next = df["low"].iloc[i + 1]

        # Bullish FVG: gap above candle i-1
        if low_next > high_prev:
            result.update(
                {
                    "bull_fvg": True,
                    "fvg_bottom": float(high_prev),
                    "fvg_top": float(low_next),
                    "fvg_mid": float((high_prev + low_next) / 2),
                    "index": i,
                }
            )
            logger.debug("Bullish FVG [%.5f – %.5f] at bar %d", high_prev, low_next, i)
            return result

        # Bearish FVG: gap below candle i-1
        if high_next < low_prev:
            result.update(
                {
                    "bear_fvg": True,
                    "fvg_bottom": float(high_next),
                    "fvg_top": float(low_prev),
                    "fvg_mid": float((low_prev + high_next) / 2),
                    "index": i,
                }
            )
            logger.debug("Bearish FVG [%.5f – %.5f] at bar %d", high_next, low_prev, i)
            return result

    return result


def price_in_fvg(price: float, fvg: dict) -> bool:
    """Return True if *price* is within the FVG zone."""
    if not (fvg.get("bull_fvg") or fvg.get("bear_fvg")):
        return False
    return fvg["fvg_bottom"] <= price <= fvg["fvg_top"]
