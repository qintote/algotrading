"""Market structure: swing highs/lows, BOS, and CHoCH detection."""

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


def get_swing_highs(df: pd.DataFrame, lookback: int = 10) -> list[dict]:
    """Return a list of swing high points in *df*.

    Each entry is {"index": int, "price": float, "time": Timestamp}.
    A swing high is a bar whose high is higher than the *lookback* bars
    on each side.
    """
    highs = []
    close = df["high"].values
    times = df.index

    for i in range(lookback, len(df) - lookback):
        window_left = close[i - lookback : i]
        window_right = close[i + 1 : i + lookback + 1]
        if close[i] > max(window_left) and close[i] > max(window_right):
            highs.append({"index": i, "price": float(close[i]), "time": times[i]})

    return highs


def get_swing_lows(df: pd.DataFrame, lookback: int = 10) -> list[dict]:
    """Return a list of swing low points in *df*.

    Each entry is {"index": int, "price": float, "time": Timestamp}.
    """
    lows = []
    low_vals = df["low"].values
    times = df.index

    for i in range(lookback, len(df) - lookback):
        window_left = low_vals[i - lookback : i]
        window_right = low_vals[i + 1 : i + lookback + 1]
        if low_vals[i] < min(window_left) and low_vals[i] < min(window_right):
            lows.append({"index": i, "price": float(low_vals[i]), "time": times[i]})

    return lows


def detect_bos(df: pd.DataFrame, lookback: int = 10) -> dict:
    """Detect the most recent Break of Structure (BOS).

    BOS = current close breaks above/below the last confirmed swing high/low.

    Returns:
        {
            "bull": bool,       # bullish BOS (break above last swing high)
            "bear": bool,       # bearish BOS (break below last swing low)
            "level": float,     # the broken level price
        }
    """
    swing_highs = get_swing_highs(df, lookback)
    swing_lows = get_swing_lows(df, lookback)

    last_close = float(df["close"].iloc[-1])
    result = {"bull": False, "bear": False, "level": 0.0}

    if swing_highs:
        last_sh = swing_highs[-1]["price"]
        if last_close > last_sh:
            result["bull"] = True
            result["level"] = last_sh

    if swing_lows:
        last_sl = swing_lows[-1]["price"]
        if last_close < last_sl:
            result["bear"] = True
            result["level"] = last_sl

    if result["bull"] or result["bear"]:
        logger.debug("BOS detected — bull=%s bear=%s level=%.5f", result["bull"], result["bear"], result["level"])

    return result


def detect_choch(df: pd.DataFrame, lookback: int = 10) -> dict:
    """Detect a Change of Character (CHoCH) — the first opposing BOS after trend.

    CHoCH signals early reversal before a full BOS sequence develops.
    Requires at least 4 swing points to establish context.

    Returns:
        {
            "choch_bull": bool,     # bullish CHoCH (bearish structure broken upward)
            "choch_bear": bool,     # bearish CHoCH (bullish structure broken downward)
            "level": float,
        }
    """
    result = {"choch_bull": False, "choch_bear": False, "level": 0.0}

    swing_highs = get_swing_highs(df, lookback)
    swing_lows = get_swing_lows(df, lookback)

    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return result

    last_close = float(df["close"].iloc[-1])

    # Detect prior downtrend: lower highs + lower lows
    prev_sh = swing_highs[-2]["price"]
    last_sh = swing_highs[-1]["price"]
    prev_sl = swing_lows[-2]["price"]
    last_sl = swing_lows[-1]["price"]

    prior_downtrend = last_sh < prev_sh and last_sl < prev_sl
    prior_uptrend = last_sh > prev_sh and last_sl > prev_sl

    # CHoCH bull: was in downtrend, now breaks above last swing high
    if prior_downtrend and last_close > last_sh:
        result["choch_bull"] = True
        result["level"] = last_sh
        logger.debug("CHoCH BULL detected @ %.5f", last_sh)

    # CHoCH bear: was in uptrend, now breaks below last swing low
    elif prior_uptrend and last_close < last_sl:
        result["choch_bear"] = True
        result["level"] = last_sl
        logger.debug("CHoCH BEAR detected @ %.5f", last_sl)

    return result
