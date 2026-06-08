"""Mid-trade reversal detection — exit early to protect profit or cut losses."""

import logging

import numpy as np
import pandas as pd

import MetaTrader5 as mt5  # type: ignore

from strategy.structure import detect_choch, detect_bos
from strategy.liquidity import detect_liquidity_sweep
from core.execution import close_position, modify_sl_tp
from alerts.telegram import send_message

logger = logging.getLogger(__name__)


class ReversalDetector:
    """Detects mid-trade reversals and acts on them."""

    def check_reversal(
        self,
        position,
        df_15m: pd.DataFrame,
        df_1h: pd.DataFrame,
    ) -> dict:
        """Evaluate all reversal signals against the open position direction.

        Returns:
            {
                "reversal_detected": bool,
                "strength": "STRONG" / "WEAK" / "NONE",
                "reason": str,
            }
        """
        direction = position.type  # 0=BUY, 1=SELL
        entry = position.price_open
        current = position.price_current

        signals: list[str] = []
        strong_count = 0
        weak_count = 0

        # 1. CHoCH on 15M against trade direction
        choch = detect_choch(df_15m)
        if direction == 0 and choch["choch_bear"]:
            signals.append("15M CHoCH bear vs BUY")
            strong_count += 1
        elif direction == 1 and choch["choch_bull"]:
            signals.append("15M CHoCH bull vs SELL")
            strong_count += 1

        # 2. Engulfing candle (2× average body) against trade direction
        if self._detect_engulfing(df_15m, direction):
            signals.append("15M engulfing candle")
            weak_count += 1

        # 3. Price sweeps back through entry order block
        if self._price_returned_through_entry(df_15m, entry, direction):
            signals.append("Price swept back through entry OB")
            strong_count += 1

        # 4. 1H BOS against trade direction
        bos_1h = detect_bos(df_1h)
        if direction == 0 and bos_1h["bear"]:
            signals.append("1H BOS bear vs BUY")
            strong_count += 1
        elif direction == 1 and bos_1h["bull"]:
            signals.append("1H BOS bull vs SELL")
            strong_count += 1

        # 5. Liquidity sweep in opposite direction
        sweep = detect_liquidity_sweep(df_15m)
        if direction == 0 and sweep["swept_high"]:
            signals.append("Liq sweep high vs BUY")
            weak_count += 1
        elif direction == 1 and sweep["swept_low"]:
            signals.append("Liq sweep low vs SELL")
            weak_count += 1

        reason = " | ".join(signals) if signals else "No reversal"

        if strong_count >= 2:
            return {"reversal_detected": True, "strength": "STRONG", "reason": reason}
        if strong_count >= 1 or weak_count >= 2:
            return {"reversal_detected": True, "strength": "WEAK", "reason": reason}

        return {"reversal_detected": False, "strength": "NONE", "reason": reason}

    def handle_reversal(
        self,
        position,
        reversal: dict,
        atr: float,
    ) -> bool:
        """Act on a detected reversal signal.

        STRONG → close 100% immediately.
        WEAK   → tighten SL to 0.5 ATR from current price.

        Returns True if any action was taken.
        """
        if not reversal["reversal_detected"]:
            return False

        ticket = position.ticket
        direction = position.type
        current = position.price_current
        reason = reversal["reason"]

        if reversal["strength"] == "STRONG":
            if close_position(ticket):
                msg = (
                    f"🚨 Reversal EXIT — ticket {ticket} closed\n"
                    f"Reason: {reason}"
                )
                logger.warning(msg)
                send_message(msg)
                return True

        elif reversal["strength"] == "WEAK":
            if direction == 0:  # BUY
                new_sl = current - (atr * 0.5)
                new_sl = max(new_sl, position.sl or 0)
            else:  # SELL
                new_sl = current + (atr * 0.5)
                new_sl = min(new_sl, position.sl) if position.sl > 0 else new_sl

            if modify_sl_tp(ticket, round(new_sl, 5), position.tp):
                msg = f"⚠️ Weak reversal — ticket {ticket} SL tightened\nReason: {reason}"
                logger.warning(msg)
                send_message(msg)
                return True

        return False

    @staticmethod
    def _detect_engulfing(df: pd.DataFrame, direction: int) -> bool:
        """Return True if the latest candle engulfs the prior candle against *direction*."""
        if len(df) < 10:
            return False

        recent = df.iloc[-1]
        prior = df.iloc[-2]

        recent_body = abs(recent["close"] - recent["open"])
        avg_body = df["close"].iloc[-10:].sub(df["open"].iloc[-10:]).abs().mean()

        if avg_body == 0:
            return False

        is_large = recent_body >= 2 * avg_body

        if direction == 0:  # BUY — look for bearish engulfing
            bearish = recent["close"] < recent["open"]
            engulfs = recent["open"] > prior["close"] and recent["close"] < prior["open"]
            return is_large and bearish and engulfs

        else:  # SELL — look for bullish engulfing
            bullish = recent["close"] > recent["open"]
            engulfs = recent["open"] < prior["close"] and recent["close"] > prior["open"]
            return is_large and bullish and engulfs

    @staticmethod
    def _price_returned_through_entry(
        df: pd.DataFrame,
        entry: float,
        direction: int,
    ) -> bool:
        """Return True if price has wicked back through the entry level."""
        last_low = float(df["low"].iloc[-1])
        last_high = float(df["high"].iloc[-1])
        last_close = float(df["close"].iloc[-1])

        if direction == 0:  # BUY: bad if price closes below entry
            return last_close < entry and last_high > entry
        else:  # SELL: bad if price closes above entry
            return last_close > entry and last_low < entry
