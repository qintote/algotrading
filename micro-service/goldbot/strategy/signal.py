"""Master signal generator — combines all SMC components into a trade signal."""

import logging
from typing import Optional

import pandas as pd

from regime.detector import RegimeState
from regime.volatility import get_current_atr
from strategy.bias import get_htf_bias
from strategy.structure import detect_bos, detect_choch
from strategy.fvg import detect_fvg
from strategy.orderblock import detect_order_block
from strategy.liquidity import detect_liquidity_sweep
from strategy.confluence import get_confluence_score, get_confluence_breakdown
from config import DEFAULT_SL_ATR_MULT

logger = logging.getLogger(__name__)


def generate_signal(
    df_daily: pd.DataFrame,
    df_4h: pd.DataFrame,
    df_1h: pd.DataFrame,
    df_15m: pd.DataFrame,
    regime: RegimeState,
) -> dict:
    """Generate a complete trade signal with entry, SL, TP levels.

    Returns a dict with keys:
        signal, entry, stop, tp1, tp2, tp3, atr, score, reason, regime, strategy_mode
    """
    no_trade = {
        "signal": "NONE",
        "entry": 0.0,
        "stop": 0.0,
        "tp1": 0.0,
        "tp2": 0.0,
        "tp3": 0.0,
        "atr": 0.0,
        "score": 0,
        "reason": "No valid setup",
        "regime": regime.reason,
        "strategy_mode": regime.preferred_strategy,
    }

    if not regime.trade_allowed:
        no_trade["reason"] = f"Trade blocked: {regime.reason}"
        return no_trade

    # ── Gather all SMC signals ────────────────────────────────────────────────
    bias = get_htf_bias(df_daily, df_4h, df_1h)
    bos_4h = detect_bos(df_4h)
    bos_1h = detect_bos(df_1h)
    bos_15m = detect_bos(df_15m)
    choch_15m = detect_choch(df_15m)
    fvg = detect_fvg(df_15m)
    ob = detect_order_block(df_15m)
    sweep = detect_liquidity_sweep(df_15m)

    score, score_breakdown = get_confluence_score(df_daily, df_4h, df_1h, df_15m, regime)

    atr = regime.current_atr
    if atr == 0.0:
        atr = get_current_atr(df_15m)

    last_close = float(df_15m["close"].iloc[-1])
    sl_distance = atr * regime.sl_multiplier

    # ── Determine signal direction ────────────────────────────────────────────
    direction = _determine_direction(bias, bos_4h, bos_1h, bos_15m, choch_15m, sweep, regime)

    if direction == "NONE":
        no_trade["score"] = score
        no_trade["atr"] = atr
        return no_trade

    # ── Build reason string ───────────────────────────────────────────────────
    reason_parts: list[str] = []
    if bias["overall"] != "NEUTRAL":
        reason_parts.append(f"HTF {bias['overall']}")
    if bos_4h["bull"] or bos_4h["bear"]:
        reason_parts.append("4H BOS")
    if bos_1h["bull"] or bos_1h["bear"]:
        reason_parts.append("1H BOS")
    if fvg["bull_fvg"] or fvg["bear_fvg"]:
        reason_parts.append("15M FVG")
    if ob["bull_ob"] or ob["bear_ob"]:
        reason_parts.append("15M OB")
    if sweep["swept_high"] or sweep["swept_low"]:
        reason_parts.append("Liq Sweep")
    if choch_15m["choch_bull"] or choch_15m["choch_bear"]:
        reason_parts.append("CHoCH")
    reason = " + ".join(reason_parts) if reason_parts else "SMC confluence"

    # ── Calculate price levels ────────────────────────────────────────────────
    if direction == "BUY":
        entry = last_close
        stop = entry - sl_distance
        tp1 = entry + sl_distance * 1.0
        tp2 = entry + sl_distance * 2.0
        tp3 = entry + sl_distance * 3.0
    else:  # SELL
        entry = last_close
        stop = entry + sl_distance
        tp1 = entry - sl_distance * 1.0
        tp2 = entry - sl_distance * 2.0
        tp3 = entry - sl_distance * 3.0

    logger.info(
        "Signal %s | score=%d | entry=%.5f SL=%.5f TP1=%.5f TP2=%.5f | %s",
        direction, score, entry, stop, tp1, tp2, reason,
    )

    return {
        "signal": direction,
        "entry": round(entry, 5),
        "stop": round(stop, 5),
        "tp1": round(tp1, 5),
        "tp2": round(tp2, 5),
        "tp3": round(tp3, 5),
        "atr": round(atr, 5),
        "score": score,
        "reason": reason,
        "regime": regime.reason,
        "strategy_mode": regime.preferred_strategy,
    }


def _determine_direction(
    bias: dict,
    bos_4h: dict,
    bos_1h: dict,
    bos_15m: dict,
    choch_15m: dict,
    sweep: dict,
    regime: RegimeState,
) -> str:
    """Return 'BUY', 'SELL', or 'NONE' based on aligned SMC signals."""
    overall_bias = bias["overall"]

    # In STRONG_DOWNTREND regime: only take SELL signals
    if regime.trend_regime == "STRONG_DOWNTREND" and overall_bias == "BULL":
        return "NONE"

    # In STRONG_TREND regime: only take BUY signals
    if regime.trend_regime == "STRONG_TREND" and overall_bias == "BEAR":
        return "NONE"

    # RANGE mode: use CHoCH as primary signal
    if regime.preferred_strategy == "RANGE":
        if choch_15m["choch_bull"]:
            return "BUY"
        if choch_15m["choch_bear"]:
            return "SELL"
        return "NONE"

    # TREND/BREAKOUT mode: require bias + 4H or 1H BOS confirmation
    if overall_bias == "BULL":
        has_confirmation = bos_4h["bull"] or bos_1h["bull"] or sweep["swept_low"]
        return "BUY" if has_confirmation else "NONE"

    if overall_bias == "BEAR":
        has_confirmation = bos_4h["bear"] or bos_1h["bear"] or sweep["swept_high"]
        return "SELL" if has_confirmation else "NONE"

    return "NONE"
