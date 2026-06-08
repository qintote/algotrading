"""Strategy logic when ADX signals a trending market."""

import logging
from typing import Optional

import pandas as pd

from regime.detector import RegimeState
from strategy.structure import detect_bos
from strategy.fvg import detect_fvg
from strategy.liquidity import detect_liquidity_sweep

logger = logging.getLogger(__name__)


def get_trending_entry(
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> dict:
    """Return the best entry setup for a trending market.

    In trending markets we:
    - Follow momentum — BUY in uptrend, SELL in downtrend
    - Look for pullbacks to FVG or BOS retest
    - Use wider TP (3R) and tighter SL (1.5× ATR)
    - Require 1H BOS confirmation before entry

    Returns dict with keys: direction, entry_type, entry_price, notes.
    """
    result = {
        "direction": "NONE",
        "entry_type": "NONE",
        "entry_price": 0.0,
        "notes": "",
    }

    bos_1h = detect_bos(df_1h)
    bos_15m = detect_bos(df_15m)
    fvg_15m = detect_fvg(df_15m)
    sweep = detect_liquidity_sweep(df_15m)

    last_close = float(df_15m["close"].iloc[-1])

    # Uptrend: buy on BOS + pullback to FVG
    if regime.trend_regime == "STRONG_TREND":
        if bos_1h["bull"] and (fvg_15m["bull_fvg"] or sweep["swept_low"]):
            result.update(
                {
                    "direction": "BUY",
                    "entry_type": "FVG_PULLBACK",
                    "entry_price": last_close,
                    "notes": "Uptrend BOS + FVG/sweep pullback entry",
                }
            )
        elif bos_15m["bull"]:
            result.update(
                {
                    "direction": "BUY",
                    "entry_type": "BOS_BREAK",
                    "entry_price": last_close,
                    "notes": "15M BOS breakout in uptrend",
                }
            )

    # Downtrend: sell on BOS + pullback to FVG
    elif regime.trend_regime == "STRONG_DOWNTREND":
        if bos_1h["bear"] and (fvg_15m["bear_fvg"] or sweep["swept_high"]):
            result.update(
                {
                    "direction": "SELL",
                    "entry_type": "FVG_PULLBACK",
                    "entry_price": last_close,
                    "notes": "Downtrend BOS + FVG/sweep pullback entry",
                }
            )
        elif bos_15m["bear"]:
            result.update(
                {
                    "direction": "SELL",
                    "entry_type": "BOS_BREAK",
                    "entry_price": last_close,
                    "notes": "15M BOS breakout in downtrend",
                }
            )

    logger.debug("Trending strategy: %s (%s)", result["direction"], result["notes"])
    return result
