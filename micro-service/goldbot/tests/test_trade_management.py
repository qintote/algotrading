"""Tests for trade management: breakeven, trailing stop, reversal detection."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


def _mock_position(
    ticket: int = 1001,
    direction: int = 0,  # 0=BUY, 1=SELL
    entry: float = 2000.0,
    current: float = 2003.0,
    sl: float = 1998.0,
    tp: float = 2005.0,
    volume: float = 0.10,
    profit: float = 30.0,
) -> MagicMock:
    pos = MagicMock()
    pos.ticket = ticket
    pos.type = direction
    pos.price_open = entry
    pos.price_current = current
    pos.sl = sl
    pos.tp = tp
    pos.volume = volume
    pos.profit = profit
    pos.magic = 20240101
    return pos


def _ohlcv(n: int = 60, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = np.cumsum(rng.normal(0.1, 0.5, n)) + 2000
    high = close + rng.uniform(0.1, 1.0, n)
    low = close - rng.uniform(0.1, 1.0, n)
    open_ = close + rng.uniform(-0.2, 0.2, n)
    idx = pd.date_range("2024-01-01", periods=n, freq="15min", tz="UTC")
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": 500.0}, index=idx)


# ── Breakeven Tests ───────────────────────────────────────────────────────────

class TestBreakevenManager:
    def test_breakeven_triggers_at_1r_profit(self) -> None:
        from trade_management.breakeven import BreakevenManager

        be = BreakevenManager()
        # ATR = 1.5, so 1R trigger = 1.5 points
        pos = _mock_position(entry=2000.0, current=2002.0, sl=1998.5)
        # Profit distance = 2.0, ATR = 1.5 → should trigger (2.0 >= 1.5)
        assert be.should_move_to_be(pos, atr=1.5) is True

    def test_breakeven_does_not_trigger_below_threshold(self) -> None:
        from trade_management.breakeven import BreakevenManager

        be = BreakevenManager()
        pos = _mock_position(entry=2000.0, current=2000.5, sl=1998.5)
        # Profit distance = 0.5, ATR = 1.5 → should NOT trigger
        assert be.should_move_to_be(pos, atr=1.5) is False

    def test_breakeven_not_triggered_twice(self) -> None:
        from trade_management.breakeven import BreakevenManager

        be = BreakevenManager()
        pos = _mock_position(entry=2000.0, current=2002.0, sl=1998.0)

        with patch("trade_management.breakeven.modify_sl_tp", return_value=True):
            result1 = be.move_to_breakeven(pos.ticket, pos.price_open, pos.type, tp=pos.tp)
            result2 = be.move_to_breakeven(pos.ticket, pos.price_open, pos.type, tp=pos.tp)

        assert result1 is True
        assert result2 is False  # Already moved

    def test_is_at_breakeven_returns_false_initially(self) -> None:
        from trade_management.breakeven import BreakevenManager

        be = BreakevenManager()
        pos = _mock_position()
        assert be.is_at_breakeven(pos) is False


# ── Trailing Stop Tests ───────────────────────────────────────────────────────

class TestTrailingStopManager:
    def test_trail_activates_at_1_5r(self) -> None:
        from trade_management.trailing_stop import TrailingStopManager

        trail = TrailingStopManager()
        # ATR = 2.0, trigger = 1.5 × ATR = 3.0
        pos = _mock_position(entry=2000.0, current=2004.0)
        assert trail.should_activate_trail(pos, atr=2.0) is True

    def test_trail_not_activated_below_threshold(self) -> None:
        from trade_management.trailing_stop import TrailingStopManager

        trail = TrailingStopManager()
        pos = _mock_position(entry=2000.0, current=2001.0)
        assert trail.should_activate_trail(pos, atr=2.0) is False

    def test_trail_sl_only_moves_forward_buy(self) -> None:
        from trade_management.trailing_stop import TrailingStopManager

        trail = TrailingStopManager()
        with patch("trade_management.trailing_stop.modify_sl_tp", return_value=True):
            pos1 = _mock_position(entry=2000.0, current=2005.0, sl=1998.0)
            trail.update_trail(pos1, atr=1.0)

            # Second call: price moved down — trail should NOT update
            pos2 = _mock_position(entry=2000.0, current=2004.0, sl=2004.0)
            result = trail.update_trail(pos2, atr=1.0)

        assert result is False  # SL would move backward


# ── Reversal Detector Tests ───────────────────────────────────────────────────

class TestReversalDetector:
    def test_no_reversal_on_calm_market(self) -> None:
        from trade_management.reversal_detector import ReversalDetector

        rd = ReversalDetector()
        df = _ohlcv(60)
        pos = _mock_position(entry=2000.0, current=2003.0, direction=0)

        with patch("trade_management.reversal_detector.detect_choch") as mock_choch, \
             patch("trade_management.reversal_detector.detect_bos") as mock_bos, \
             patch("trade_management.reversal_detector.detect_liquidity_sweep") as mock_sweep:

            mock_choch.return_value = {"choch_bull": False, "choch_bear": False, "level": 0.0}
            mock_bos.return_value = {"bull": False, "bear": False, "level": 0.0}
            mock_sweep.return_value = {"swept_high": False, "swept_low": False, "sweep_level": 0.0}

            result = rd.check_reversal(pos, df, df)

        assert result["reversal_detected"] is False
        assert result["strength"] == "NONE"

    def test_choch_against_buy_triggers_strong_reversal(self) -> None:
        from trade_management.reversal_detector import ReversalDetector

        rd = ReversalDetector()
        df = _ohlcv(60)
        pos = _mock_position(direction=0)  # BUY position

        with patch("trade_management.reversal_detector.detect_choch") as mock_choch, \
             patch("trade_management.reversal_detector.detect_bos") as mock_bos, \
             patch("trade_management.reversal_detector.detect_liquidity_sweep") as mock_sweep:

            mock_choch.return_value = {"choch_bull": False, "choch_bear": True, "level": 1999.0}
            mock_bos.return_value = {"bull": False, "bear": True, "level": 1998.0}
            mock_sweep.return_value = {"swept_high": False, "swept_low": False, "sweep_level": 0.0}

            result = rd.check_reversal(pos, df, df)

        assert result["reversal_detected"] is True
        assert result["strength"] == "STRONG"


# ── Exit Manager Tests ────────────────────────────────────────────────────────

class TestExitManager:
    def test_tp1_closes_half_position(self) -> None:
        from trade_management.exit_manager import ExitManager

        em = ExitManager()

        # BUY: entry=2000, sl=1998 → risk=2 → TP1=2002
        pos = _mock_position(entry=2000.0, sl=1998.0, current=2002.5, direction=0, tp=2004.0)

        with patch("trade_management.exit_manager.close_position", return_value=True) as mock_close, \
             patch("trade_management.exit_manager.modify_sl_tp", return_value=True), \
             patch("trade_management.exit_manager.send_message"):

            result = em.check_tp1(pos)

        assert result is True
        mock_close.assert_called_once()
        call_args = mock_close.call_args
        assert call_args[0][0] == pos.ticket  # correct ticket

    def test_tp1_not_triggered_below_level(self) -> None:
        from trade_management.exit_manager import ExitManager

        em = ExitManager()
        # Price below TP1: entry=2000, sl=1998 → TP1=2002, current=2001
        pos = _mock_position(entry=2000.0, sl=1998.0, current=2001.0, direction=0, tp=2004.0)

        with patch("trade_management.exit_manager.close_position") as mock_close:
            result = em.check_tp1(pos)

        assert result is False
        mock_close.assert_not_called()

    def test_tp1_not_triggered_twice(self) -> None:
        from trade_management.exit_manager import ExitManager

        em = ExitManager()
        em.mark_tp1_closed(1001)
        pos = _mock_position(entry=2000.0, sl=1998.0, current=2003.0)

        with patch("trade_management.exit_manager.close_position") as mock_close:
            result = em.check_tp1(pos)

        assert result is False
        mock_close.assert_not_called()
