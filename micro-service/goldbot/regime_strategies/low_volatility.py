"""Strategy logic during ATR contraction (low volatility)."""

import logging

import pandas as pd

from regime.detector import RegimeState
from strategy.structure import detect_bos
from strategy.fvg import detect_fvg
from strategy.orderblock import detect_order_block

logger = logging.getLogger(__name__)


def get_low_vol_entry(
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> dict:
    """Return a low-volatility breakout setup.

    During ATR contraction (compression):
    - Price is coiling — a breakout is likely
    - Tighten SL to 1× ATR
    - Look for price approaching a key OB or FVG
    - Wait for the first BOS after compression to confirm breakout direction

    Returns dict with keys: direction, entry_type, entry_price, notes.
    """
    result = {
        "direction": "NONE",
        "entry_type": "NONE",
        "entry_price": 0.0,
        "notes": "",
    }

    bos_15m = detect_bos(df_15m)
    fvg = detect_fvg(df_15m)
    ob = detect_order_block(df_15m)

    last_close = float(df_15m["close"].iloc[-1])

    # In low vol, wait for the initial BOS to confirm direction
    # then enter on FVG or OB retest
    if bos_15m["bull"] and (fvg["bull_fvg"] or ob["bull_ob"]):
        result.update(
            {
                "direction": "BUY",
                "entry_type": "BREAKOUT_COMPRESSION",
                "entry_price": last_close,
                "notes": "Low vol breakout — 15M BOS + FVG/OB",
            }
        )
    elif bos_15m["bear"] and (fvg["bear_fvg"] or ob["bear_ob"]):
        result.update(
            {
                "direction": "SELL",
                "entry_type": "BREAKOUT_COMPRESSION",
                "entry_price": last_close,
                "notes": "Low vol breakout — 15M BOS + FVG/OB",
            }
        )
    else:
        result["notes"] = "Low vol — waiting for breakout confirmation"

    logger.debug("Low vol strategy: %s (%s)", result["direction"], result["notes"])
    return result
