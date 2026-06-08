"""Multi-timeframe confluence scorer (0–100)."""

import logging
from typing import Optional

import pandas as pd

from regime.detector import RegimeState
from strategy.bias import get_htf_bias
from strategy.structure import detect_bos
from strategy.fvg import detect_fvg
from strategy.orderblock import detect_order_block
from strategy.liquidity import detect_liquidity_sweep

logger = logging.getLogger(__name__)


def get_confluence_score(
    df_daily: pd.DataFrame,
    df_4h: pd.DataFrame,
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> tuple[int, dict]:
    """Score the current setup from 0 to 100.

    Returns (total_score, breakdown_dict) where breakdown maps each check
    to the points it contributed.
    """
    scores: dict[str, int] = {}

    bias = get_htf_bias(df_daily, df_4h, df_1h)

    # Daily bias aligned with 4H
    if bias["daily"] != "NEUTRAL" and bias["daily"] == bias["h4"]:
        scores["daily_bias_alignment"] = 20
    else:
        scores["daily_bias_alignment"] = 0

    # 4H BOS confirmation
    bos_4h = detect_bos(df_4h)
    if bos_4h["bull"] or bos_4h["bear"]:
        scores["4h_bos"] = 15
    else:
        scores["4h_bos"] = 0

    # 1H BOS confirmation
    bos_1h = detect_bos(df_1h)
    if bos_1h["bull"] or bos_1h["bear"]:
        scores["1h_bos"] = 15
    else:
        scores["1h_bos"] = 0

    # 15M FVG present
    fvg = detect_fvg(df_15m)
    if fvg["bull_fvg"] or fvg["bear_fvg"]:
        scores["15m_fvg"] = 10
    else:
        scores["15m_fvg"] = 0

    # 15M Order Block present
    ob = detect_order_block(df_15m)
    if ob["bull_ob"] or ob["bear_ob"]:
        scores["15m_ob"] = 10
    else:
        scores["15m_ob"] = 0

    # Liquidity sweep
    sweep = detect_liquidity_sweep(df_15m)
    if sweep["swept_high"] or sweep["swept_low"]:
        scores["liquidity_sweep"] = 10
    else:
        scores["liquidity_sweep"] = 0

    # Session quality
    if regime.session in ("LONDON", "OVERLAP"):
        scores["session"] = 10
    elif regime.session == "NY":
        scores["session"] = 7
    else:
        scores["session"] = 0

    # ADX trending
    if regime.trend_regime in ("STRONG_TREND", "STRONG_DOWNTREND"):
        scores["adx_trend"] = 5
    elif regime.trend_regime == "WEAK_TREND":
        scores["adx_trend"] = 2
    else:
        scores["adx_trend"] = 0

    # ATR normal or high (not low vol)
    if regime.volatility_regime in ("NORMAL_VOL", "HIGH_VOL"):
        scores["atr_vol"] = 5
    else:
        scores["atr_vol"] = 0

    total = sum(scores.values())
    logger.info("Confluence score: %d/100 — %s", total, scores)
    return total, scores


def get_confluence_breakdown(scores: dict) -> str:
    """Format the score breakdown as a human-readable string."""
    lines = [f"  {k}: +{v}" for k, v in scores.items() if v > 0]
    total = sum(scores.values())
    lines.append(f"  TOTAL: {total}/100")
    return "\n".join(lines)
