"""Strategy logic during ATR expansion (high volatility)."""

import logging

import pandas as pd

from regime.detector import RegimeState
from strategy.structure import detect_bos
from strategy.liquidity import detect_liquidity_sweep

logger = logging.getLogger(__name__)


def get_high_vol_entry(
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> dict:
    """Return a high-volatility entry setup.

    During ATR expansion:
    - Widen SL to 2× ATR to avoid being stopped by noise
    - Reduce lot size by 25% (handled in regime multipliers)
    - Only trade with strong momentum confirmation (BOS + liquidity sweep)
    - Look for breakout trades in trend direction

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
    sweep = detect_liquidity_sweep(df_15m)

    last_close = float(df_15m["close"].iloc[-1])

    # In high vol, require BOTH BOS and a sweep for conviction
    bullish_setup = (bos_1h["bull"] or bos_15m["bull"]) and sweep["swept_low"]
    bearish_setup = (bos_1h["bear"] or bos_15m["bear"]) and sweep["swept_high"]

    if bullish_setup and regime.trend_regime != "STRONG_DOWNTREND":
        result.update(
            {
                "direction": "BUY",
                "entry_type": "BREAKOUT_HIGH_VOL",
                "entry_price": last_close,
                "notes": "High vol BOS + sweep — breakout long",
            }
        )
    elif bearish_setup and regime.trend_regime != "STRONG_TREND":
        result.update(
            {
                "direction": "SELL",
                "entry_type": "BREAKOUT_HIGH_VOL",
                "entry_price": last_close,
                "notes": "High vol BOS + sweep — breakout short",
            }
        )
    else:
        result["notes"] = "High vol — insufficient confirmation for entry"

    logger.debug("High vol strategy: %s (%s)", result["direction"], result["notes"])
    return result
