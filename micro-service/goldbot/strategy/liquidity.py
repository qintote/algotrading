"""Liquidity sweep and equal high/low detection."""

import logging
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def detect_equal_highs(df: pd.DataFrame, tolerance: float = 0.001) -> list[float]:
    """Return price levels where two or more swing highs cluster together.

    *tolerance* is a fraction of price (e.g. 0.001 = 0.1%).
    These levels represent resting sell-stop liquidity above the market.
    """
    highs = df["high"].values
    eqh_levels: list[float] = []

    for i in range(1, len(highs)):
        for j in range(max(0, i - 20), i):
            pct_diff = abs(highs[i] - highs[j]) / highs[j]
            if pct_diff <= tolerance and highs[i] not in eqh_levels:
                eqh_levels.append(float(highs[i]))

    return eqh_levels


def detect_equal_lows(df: pd.DataFrame, tolerance: float = 0.001) -> list[float]:
    """Return price levels where two or more swing lows cluster together.

    These levels represent resting buy-stop liquidity below the market.
    """
    lows = df["low"].values
    eql_levels: list[float] = []

    for i in range(1, len(lows)):
        for j in range(max(0, i - 20), i):
            pct_diff = abs(lows[i] - lows[j]) / lows[j]
            if pct_diff <= tolerance and lows[i] not in eql_levels:
                eql_levels.append(float(lows[i]))

    return eql_levels


def detect_liquidity_sweep(
    df: pd.DataFrame,
    tolerance: float = 0.001,
    lookback: int = 5,
) -> dict:
    """Detect if the most recent candle(s) swept liquidity above or below.

    A sweep = price wicked past an EQH/EQL level then closed back inside.

    Returns:
        {
            "swept_high": bool,     # stop hunt above highs (bearish signal)
            "swept_low": bool,      # stop hunt below lows (bullish signal)
            "sweep_level": float,   # the swept price level
        }
    """
    result = {"swept_high": False, "swept_low": False, "sweep_level": 0.0}

    if len(df) < 10:
        return result

    # Use data excluding last *lookback* bars to find EQH/EQL levels
    reference_df = df.iloc[:-lookback]
    recent_df = df.iloc[-lookback:]

    eqh_levels = detect_equal_highs(reference_df, tolerance)
    eql_levels = detect_equal_lows(reference_df, tolerance)

    recent_high = recent_df["high"].max()
    recent_low = recent_df["low"].min()
    last_close = float(df["close"].iloc[-1])

    # Swept high: wick above EQH, close back below it
    for level in eqh_levels:
        if recent_high > level and last_close < level:
            result["swept_high"] = True
            result["sweep_level"] = level
            logger.debug("Liquidity sweep HIGH at %.5f — bearish signal", level)
            return result

    # Swept low: wick below EQL, close back above it
    for level in eql_levels:
        if recent_low < level and last_close > level:
            result["swept_low"] = True
            result["sweep_level"] = level
            logger.debug("Liquidity sweep LOW at %.5f — bullish signal", level)
            return result

    return result
