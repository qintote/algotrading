"""ADX-based trend regime detection (pure pandas — no TA-Lib)."""

import logging

import numpy as np
import pandas as pd

from config import ADX_STRONG_THRESHOLD, ADX_WEAK_THRESHOLD

logger = logging.getLogger(__name__)


def calculate_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """Compute +DI, -DI, and ADX columns and append them to a copy of *df*.

    Uses Wilder smoothing (exponential with alpha=1/period).
    """
    df = df.copy()
    high = df["high"]
    low = df["low"]
    close = df["close"]

    # True Range
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    # Directional movement
    up_move = high - high.shift(1)
    down_move = low.shift(1) - low

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    # Wilder smoothing via EWM (adjust=False mimics Wilder).
    # Use .values throughout so all Series share a plain RangeIndex —
    # mixing DatetimeIndex (from tr) with RangeIndex causes index-alignment
    # expansion that doubles the length when dividing.
    alpha = 1.0 / period
    atr_w = pd.Series(tr.values).ewm(alpha=alpha, adjust=False).mean()
    plus_dm_w = pd.Series(plus_dm).ewm(alpha=alpha, adjust=False).mean()
    minus_dm_w = pd.Series(minus_dm).ewm(alpha=alpha, adjust=False).mean()

    atr_safe = atr_w.replace(0, np.nan)
    plus_di = 100.0 * plus_dm_w / atr_safe
    minus_di = 100.0 * minus_dm_w / atr_safe

    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=alpha, adjust=False).mean()

    df["+DI"] = plus_di.values
    df["-DI"] = minus_di.values
    df["ADX"] = adx.values
    return df


def get_trend_regime(df: pd.DataFrame, period: int = 14) -> str:
    """Classify the current trend regime from the latest bar.

    Returns one of:
        "STRONG_TREND"      — ADX > 25, +DI > -DI (bullish)
        "STRONG_DOWNTREND"  — ADX > 25, -DI > +DI (bearish)
        "WEAK_TREND"        — ADX 20–25
        "RANGING"           — ADX < 20
    """
    if "+DI" not in df.columns or "ADX" not in df.columns:
        df = calculate_adx(df, period)

    last = df.iloc[-1]
    adx = last["ADX"]
    plus_di = last["+DI"]
    minus_di = last["-DI"]

    if pd.isna(adx):
        logger.warning("ADX is NaN — defaulting to RANGING")
        return "RANGING"

    if adx >= ADX_STRONG_THRESHOLD:
        regime = "STRONG_TREND" if plus_di >= minus_di else "STRONG_DOWNTREND"
    elif adx >= ADX_WEAK_THRESHOLD:
        regime = "WEAK_TREND"
    else:
        regime = "RANGING"

    logger.debug("Trend regime: %s (ADX=%.1f +DI=%.1f -DI=%.1f)", regime, adx, plus_di, minus_di)
    return regime
