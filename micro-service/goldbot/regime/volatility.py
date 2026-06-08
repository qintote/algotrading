"""ATR-based volatility regime detection."""

import logging

import numpy as np
import pandas as pd

from config import ATR_HIGH_MULTIPLIER, ATR_LOW_MULTIPLIER

logger = logging.getLogger(__name__)


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Return a Series of ATR values using Wilder smoothing."""
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    alpha = 1.0 / period
    return tr.ewm(alpha=alpha, adjust=False).mean()


def calculate_atr_ma(
    df: pd.DataFrame,
    atr_period: int = 14,
    ma_period: int = 50,
) -> pd.DataFrame:
    """Append ATR, ATR_MA, and ATR_RATIO columns to a copy of *df*.

    ATR_RATIO = current ATR / ATR_MA (> 1 means expanding volatility).
    """
    df = df.copy()
    df["ATR"] = calculate_atr(df, atr_period)
    df["ATR_MA"] = df["ATR"].rolling(ma_period).mean()
    df["ATR_RATIO"] = df["ATR"] / df["ATR_MA"].replace(0, np.nan)
    return df


def get_volatility_regime(
    df: pd.DataFrame,
    atr_period: int = 14,
    ma_period: int = 50,
) -> str:
    """Classify current volatility regime from the latest bar.

    Returns one of:
        "HIGH_VOL"    — ATR > 1.5× ATR_MA
        "NORMAL_VOL"  — ATR within 0.8–1.5× ATR_MA
        "LOW_VOL"     — ATR < 0.8× ATR_MA
    """
    if "ATR_RATIO" not in df.columns:
        df = calculate_atr_ma(df, atr_period, ma_period)

    ratio = df["ATR_RATIO"].iloc[-1]
    atr = df["ATR"].iloc[-1]

    if np.isnan(ratio):
        logger.warning("ATR_RATIO is NaN — defaulting to NORMAL_VOL")
        return "NORMAL_VOL"

    if ratio >= ATR_HIGH_MULTIPLIER:
        regime = "HIGH_VOL"
    elif ratio < ATR_LOW_MULTIPLIER:
        regime = "LOW_VOL"
    else:
        regime = "NORMAL_VOL"

    logger.debug("Volatility regime: %s (ATR=%.4f ratio=%.2f)", regime, atr, ratio)
    return regime


def get_current_atr(df: pd.DataFrame, period: int = 14) -> float:
    """Return the most recent ATR value."""
    if "ATR" not in df.columns:
        df = calculate_atr_ma(df, period)
    return float(df["ATR"].iloc[-1])
