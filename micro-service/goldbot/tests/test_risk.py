"""Tests for risk management: adaptive sizing, drawdown, lot calculation."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


# ── Adaptive Sizer ────────────────────────────────────────────────────────────

class TestAdaptiveSizer:
    def test_base_risk_at_startup(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        sizer = AdaptiveSizer(base_risk_pct=1.5)
        assert sizer.get_current_risk_pct() == 1.5

    def test_two_wins_increase_risk(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        with patch("risk.adaptive_sizing.send_message"):
            sizer = AdaptiveSizer(base_risk_pct=1.5)
            sizer.update("WIN")
            sizer.update("WIN")

        assert sizer.get_current_risk_pct() == 2.0

    def test_loss_resets_to_base(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        with patch("risk.adaptive_sizing.send_message"):
            sizer = AdaptiveSizer(base_risk_pct=1.5)
            sizer.update("WIN")
            sizer.update("WIN")
            assert sizer.get_current_risk_pct() == 2.0

            sizer.update("LOSS")
            assert sizer.get_current_risk_pct() == 1.5

    def test_three_consecutive_losses_drops_to_minimum(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        with patch("risk.adaptive_sizing.send_message"):
            sizer = AdaptiveSizer(base_risk_pct=1.5)
            sizer.update("LOSS")
            sizer.update("LOSS")
            sizer.update("LOSS")

        assert sizer.get_current_risk_pct() == 0.5

    def test_risk_never_exceeds_maximum(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        with patch("risk.adaptive_sizing.send_message"):
            sizer = AdaptiveSizer(base_risk_pct=1.5)
            for _ in range(10):
                sizer.update("WIN")

        assert sizer.get_current_risk_pct() <= 2.0

    def test_risk_never_drops_below_minimum(self) -> None:
        from risk.adaptive_sizing import AdaptiveSizer

        with patch("risk.adaptive_sizing.send_message"):
            sizer = AdaptiveSizer(base_risk_pct=1.5)
            for _ in range(10):
                sizer.update("LOSS")

        assert sizer.get_current_risk_pct() >= 0.5


# ── Drawdown Manager ──────────────────────────────────────────────────────────

class TestDrawdownManager:
    def test_no_drawdown_at_start(self) -> None:
        from risk.drawdown import DrawdownManager

        dd = DrawdownManager()
        dd.reset_daily(10000.0)
        assert dd.get_dd_pct() == 0.0

    def test_5pct_dd_triggers_kill_switch(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9499.0)  # just over 5% loss

        assert dd.is_kill_switch_triggered() is True

    def test_kill_switch_not_triggered_at_4pct(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9600.0)  # 4% loss

        assert dd.is_kill_switch_triggered() is False

    def test_kill_switch_triggers_at_exactly_5pct(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9500.0)  # exactly 5%

        assert dd.is_kill_switch_triggered() is True

    def test_lot_multiplier_zero_after_kill_switch(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9400.0)  # 6% loss

        assert dd.get_lot_multiplier() == 0.0

    def test_lot_multiplier_halved_at_3pct_dd(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9699.0)  # ~3.0% loss (triggers warning)

        assert dd.get_lot_multiplier() == 0.5

    def test_daily_reset_clears_kill_switch(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9400.0)
            assert dd.is_kill_switch_triggered() is True

            dd.reset_daily(9400.0)  # new day
        assert dd.is_kill_switch_triggered() is False

    def test_dd_pct_calculation_is_accurate(self) -> None:
        from risk.drawdown import DrawdownManager

        with patch("risk.drawdown.send_message"):
            dd = DrawdownManager()
            dd.reset_daily(10000.0)
            dd.update(9800.0)

        assert abs(dd.get_dd_pct() - 2.0) < 0.01


# ── Lot Sizing ────────────────────────────────────────────────────────────────

class TestLotSizing:
    def test_lot_size_proportional_to_risk(self) -> None:
        from risk.sizing import calculate_lot_size

        mock_info = MagicMock()
        mock_info.trade_tick_value = 1.0
        mock_info.trade_tick_size = 0.01
        mock_info.volume_min = 0.01
        mock_info.volume_max = 100.0
        mock_info.volume_step = 0.01

        with patch("risk.sizing.mt5.symbol_info", return_value=mock_info), \
             patch("risk.sizing.get_balance", return_value=10000.0):

            lot_1pct = calculate_lot_size("XAUUSD", stop_distance_price=2.0, risk_pct=1.0)
            lot_2pct = calculate_lot_size("XAUUSD", stop_distance_price=2.0, risk_pct=2.0)

        assert lot_2pct > lot_1pct

    def test_wider_stop_gives_smaller_lot(self) -> None:
        from risk.sizing import calculate_lot_size

        mock_info = MagicMock()
        mock_info.trade_tick_value = 1.0
        mock_info.trade_tick_size = 0.01
        mock_info.volume_min = 0.01
        mock_info.volume_max = 100.0
        mock_info.volume_step = 0.01

        with patch("risk.sizing.mt5.symbol_info", return_value=mock_info), \
             patch("risk.sizing.get_balance", return_value=10000.0):

            tight_stop_lot = calculate_lot_size("XAUUSD", stop_distance_price=1.0, risk_pct=1.5)
            wide_stop_lot = calculate_lot_size("XAUUSD", stop_distance_price=4.0, risk_pct=1.5)

        assert tight_stop_lot > wide_stop_lot

    def test_minimum_lot_returned_on_invalid_input(self) -> None:
        from risk.sizing import calculate_lot_size

        mock_info = MagicMock()
        mock_info.trade_tick_value = 1.0
        mock_info.trade_tick_size = 0.01
        mock_info.volume_min = 0.01
        mock_info.volume_max = 100.0
        mock_info.volume_step = 0.01

        with patch("risk.sizing.mt5.symbol_info", return_value=mock_info), \
             patch("risk.sizing.get_balance", return_value=10000.0):

            lot = calculate_lot_size("XAUUSD", stop_distance_price=0.0, risk_pct=1.5)

        assert lot == 0.01
