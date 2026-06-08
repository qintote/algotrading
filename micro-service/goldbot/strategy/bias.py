"""Higher-timeframe (HTF) directional bias: Daily + 4H + 1H."""

import logging

import pandas as pd

from strategy.structure import detect_bos

logger = logging.getLogger(__name__)


def _get_htf_bias(df: pd.DataFrame, label: str) -> str:
    """Return 'BULL', 'BEAR', or 'NEUTRAL' for a single timeframe."""
    bos = detect_bos(df)
    if bos["bull"]:
        logger.debug("%s bias: BULL (BOS above %.5f)", label, bos["level"])
        return "BULL"
    if bos["bear"]:
        logger.debug("%s bias: BEAR (BOS below %.5f)", label, bos["level"])
        return "BEAR"

    # Fallback: compare last close vs midpoint of last 50-bar range
    close = df["close"].iloc[-1]
    high_50 = df["high"].iloc[-50:].max()
    low_50 = df["low"].iloc[-50:].min()
    mid = (high_50 + low_50) / 2

    if close > mid:
        return "BULL"
    if close < mid:
        return "BEAR"
    return "NEUTRAL"


def get_htf_bias(
    df_daily: pd.DataFrame,
    df_4h: pd.DataFrame,
    df_1h: pd.DataFrame,
) -> dict:
    """Return multi-timeframe bias and a combined overall bias.

    Returns:
        {
            "daily": "BULL" / "BEAR" / "NEUTRAL",
            "h4":    "BULL" / "BEAR" / "NEUTRAL",
            "h1":    "BULL" / "BEAR" / "NEUTRAL",
            "overall": "BULL" / "BEAR" / "NEUTRAL",
            "aligned": bool,    # True if all 3 agree
        }
    """
    daily_bias = _get_htf_bias(df_daily, "Daily")
    h4_bias = _get_htf_bias(df_4h, "4H")
    h1_bias = _get_htf_bias(df_1h, "1H")

    biases = [daily_bias, h4_bias, h1_bias]
    bull_count = biases.count("BULL")
    bear_count = biases.count("BEAR")

    if bull_count >= 2:
        overall = "BULL"
    elif bear_count >= 2:
        overall = "BEAR"
    else:
        overall = "NEUTRAL"

    aligned = bull_count == 3 or bear_count == 3

    logger.info(
        "HTF Bias — Daily:%s 4H:%s 1H:%s → %s (aligned=%s)",
        daily_bias, h4_bias, h1_bias, overall, aligned,
    )

    return {
        "daily": daily_bias,
        "h4": h4_bias,
        "h1": h1_bias,
        "overall": overall,
        "aligned": aligned,
    }
