"""Order Block detection."""

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


def detect_order_block(df: pd.DataFrame, lookback: int = 50) -> dict:
    """Detect the most recent bullish or bearish Order Block.

    A bullish OB is the last bearish (down) candle before a strong bullish move
    that creates a BOS.  Price returning to this zone is a buy signal.

    A bearish OB is the last bullish (up) candle before a strong bearish move
    that creates a BOS.  Price returning to this zone is a sell signal.

    'Strong move' = the subsequent candle body is >= 1.5× the OB candle body.

    Returns:
        {
            "bull_ob": bool,
            "bear_ob": bool,
            "ob_top": float,
            "ob_bottom": float,
            "ob_mid": float,
            "index": int,
        }
    """
    result = {
        "bull_ob": False,
        "bear_ob": False,
        "ob_top": 0.0,
        "ob_bottom": 0.0,
        "ob_mid": 0.0,
        "index": -1,
    }

    check_range = min(lookback, len(df) - 2)

    for i in range(len(df) - 2, max(1, len(df) - check_range - 2), -1):
        candle = df.iloc[i]
        next_candle = df.iloc[i + 1]

        ob_body = abs(candle["close"] - candle["open"])
        next_body = abs(next_candle["close"] - next_candle["open"])

        if ob_body == 0:
            continue

        strong_move = next_body >= 1.5 * ob_body
        if not strong_move:
            continue

        # Bullish OB: bearish candle followed by strong bullish candle
        candle_bearish = candle["close"] < candle["open"]
        next_bullish = next_candle["close"] > next_candle["open"]
        if candle_bearish and next_bullish:
            result.update(
                {
                    "bull_ob": True,
                    "ob_bottom": float(candle["low"]),
                    "ob_top": float(candle["open"]),   # top of bearish body
                    "ob_mid": float((candle["low"] + candle["open"]) / 2),
                    "index": i,
                }
            )
            logger.debug("Bullish OB [%.5f – %.5f] at bar %d", candle["low"], candle["open"], i)
            return result

        # Bearish OB: bullish candle followed by strong bearish candle
        candle_bullish = candle["close"] > candle["open"]
        next_bearish = next_candle["close"] < next_candle["open"]
        if candle_bullish and next_bearish:
            result.update(
                {
                    "bear_ob": True,
                    "ob_bottom": float(candle["open"]),  # bottom of bullish body
                    "ob_top": float(candle["high"]),
                    "ob_mid": float((candle["open"] + candle["high"]) / 2),
                    "index": i,
                }
            )
            logger.debug("Bearish OB [%.5f – %.5f] at bar %d", candle["open"], candle["high"], i)
            return result

    return result


def price_in_ob(price: float, ob: dict) -> bool:
    """Return True if *price* is inside the Order Block zone."""
    if not (ob.get("bull_ob") or ob.get("bear_ob")):
        return False
    return ob["ob_bottom"] <= price <= ob["ob_top"]
