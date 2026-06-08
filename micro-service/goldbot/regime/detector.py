"""Master regime detector — combines trend, volatility, session, and news."""

import logging
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from config import MIN_CONFLUENCE_SCORE
from regime.trend import get_trend_regime, calculate_adx
from regime.volatility import get_volatility_regime, calculate_atr_ma, get_current_atr
from regime.session import get_session_regime, SessionRegime
from regime.macro import is_news_blackout, get_next_news_event

logger = logging.getLogger(__name__)


@dataclass
class RegimeState:
    """Complete market regime at a given moment."""

    trend_regime: str
    volatility_regime: str
    session: str
    news_blackout: bool
    next_news: Optional[dict]
    trade_allowed: bool
    sl_multiplier: float
    tp_multiplier: float
    lot_multiplier: float
    confluence_threshold: int
    preferred_strategy: str  # "TREND" / "RANGE" / "BREAKOUT" / "AVOID"
    reason: str
    current_atr: float = 0.0


def detect_regime(
    df_htf: pd.DataFrame,
    df_ltf: pd.DataFrame,
) -> RegimeState:
    """Combine all regime signals into a single RegimeState.

    Args:
        df_htf: Higher-timeframe OHLCV (e.g. 1H) for ADX/volatility.
        df_ltf: Lower-timeframe OHLCV (e.g. 15M) for fine-grained ATR.

    Returns a fully populated RegimeState with stacked multipliers.
    """
    # ── Individual regime signals ─────────────────────────────────────────────
    df_htf_adx = calculate_adx(df_htf)
    df_htf_vol = calculate_atr_ma(df_htf)

    trend = get_trend_regime(df_htf_adx)
    volatility = get_volatility_regime(df_htf_vol)
    session_regime: SessionRegime = get_session_regime()
    blackout = is_news_blackout()
    next_news = get_next_news_event()
    current_atr = get_current_atr(df_ltf)

    # ── Base multipliers from session ─────────────────────────────────────────
    sl_mult = session_regime.sl_multiplier
    tp_mult = session_regime.tp_multiplier
    lot_mult = session_regime.lot_multiplier

    # ── Apply volatility adjustments ──────────────────────────────────────────
    if volatility == "HIGH_VOL":
        sl_mult *= 1.33     # wider stop in high vol
        lot_mult *= 0.75    # smaller size
    elif volatility == "LOW_VOL":
        sl_mult *= 0.67     # tighter stop in low vol

    # ── Determine preferred strategy ──────────────────────────────────────────
    if trend in ("STRONG_TREND", "STRONG_DOWNTREND"):
        preferred_strategy = "TREND"
        tp_mult *= 1.5      # wider TP in strong trends
    elif trend == "RANGING":
        preferred_strategy = "RANGE"
        tp_mult *= 0.75     # tighter TP in range
    else:
        preferred_strategy = session_regime.preferred_direction

    # ── Best conditions: trending + high vol ──────────────────────────────────
    if trend in ("STRONG_TREND", "STRONG_DOWNTREND") and volatility == "HIGH_VOL":
        lot_mult = min(lot_mult * 1.25, 1.25)

    # ── Worst conditions: ranging + low vol ──────────────────────────────────
    if trend == "RANGING" and volatility == "LOW_VOL":
        preferred_strategy = "AVOID"

    # ── Confluence threshold ──────────────────────────────────────────────────
    if trend == "WEAK_TREND":
        confluence_threshold = 70
    elif preferred_strategy == "AVOID":
        confluence_threshold = 90   # effectively blocks trades
    else:
        confluence_threshold = MIN_CONFLUENCE_SCORE

    # ── Trade gate ───────────────────────────────────────────────────────────
    trade_allowed = (
        session_regime.trade_allowed
        and not blackout
        and preferred_strategy != "AVOID"
    )

    # ── Human-readable reason ─────────────────────────────────────────────────
    reason_parts = [trend, volatility, session_regime.session]
    if blackout:
        reason_parts.append("NEWS_BLACKOUT")
    if not session_regime.trade_allowed:
        reason_parts.append("SESSION_OFF")
    reason = " | ".join(reason_parts)

    state = RegimeState(
        trend_regime=trend,
        volatility_regime=volatility,
        session=session_regime.session,
        news_blackout=blackout,
        next_news=next_news,
        trade_allowed=trade_allowed,
        sl_multiplier=round(sl_mult, 3),
        tp_multiplier=round(tp_mult, 3),
        lot_multiplier=round(lot_mult, 3),
        confluence_threshold=confluence_threshold,
        preferred_strategy=preferred_strategy,
        reason=reason,
        current_atr=current_atr,
    )

    logger.info("Regime: %s | trade_allowed=%s", reason, trade_allowed)
    return state
