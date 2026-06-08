"""Tests for the regime detection engine."""

import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

import numpy as np
import pandas as pd
import pytest

# Add project root so imports work without installing
sys.path.insert(0, str(Path(__file__).parent.parent))


def _make_df(n: int = 100, trend: str = "up", volatility: str = "normal") -> pd.DataFrame:
    """Build a synthetic OHLCV DataFrame."""
    rng = np.random.default_rng(42)
    if trend == "up":
        close = np.cumsum(rng.normal(0.5, 1.0, n)) + 2000
    elif trend == "down":
        close = np.cumsum(rng.normal(-0.5, 1.0, n)) + 2000
    else:
        close = np.cumsum(rng.normal(0, 0.3, n)) + 2000

    spread = 1.5 if volatility == "high" else 0.3
    high = close + rng.uniform(0.1, spread, n)
    low = close - rng.uniform(0.1, spread, n)
    open_ = close + rng.uniform(-0.2, 0.2, n)

    index = pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": 1000.0}, index=index)


# ── Trend Regime ──────────────────────────────────────────────────────────────

class TestTrendRegime:
    def test_strong_uptrend_returns_strong_trend(self) -> None:
        from regime.trend import calculate_adx, get_trend_regime

        df = _make_df(200, trend="up")
        regime = get_trend_regime(df)
        # In a clear uptrend, ADX should be above 20 at minimum
        assert regime in ("STRONG_TREND", "WEAK_TREND"), f"Expected trend, got {regime}"

    def test_ranging_market_returns_ranging(self) -> None:
        from regime.trend import get_trend_regime

        df = _make_df(200, trend="flat")
        regime = get_trend_regime(df)
        assert regime in ("RANGING", "WEAK_TREND"), f"Expected ranging, got {regime}"

    def test_adx_columns_present_after_calculation(self) -> None:
        from regime.trend import calculate_adx

        df = _make_df(100)
        result = calculate_adx(df)
        assert "+DI" in result.columns
        assert "-DI" in result.columns
        assert "ADX" in result.columns

    def test_adx_values_non_negative(self) -> None:
        from regime.trend import calculate_adx

        df = _make_df(100)
        result = calculate_adx(df)
        adx_clean = result["ADX"].dropna()
        assert (adx_clean >= 0).all()


# ── Volatility Regime ─────────────────────────────────────────────────────────

class TestVolatilityRegime:
    def test_low_volatility_returns_low_vol(self) -> None:
        from regime.volatility import get_volatility_regime

        # Build 200 bars: first 100 with normal ATR (~2 pts), last 100 ultra-tight (0.01 pts).
        # The ATR_MA (50-bar) will be computed over the ultra-tight tail, so
        # the last ATR will be ~0.01 while ATR_MA is still elevated → ratio << 0.8.
        n_normal = 100
        n_low = 100
        rng = np.random.default_rng(99)

        # Normal-vol bars
        close_n = np.cumsum(rng.normal(0, 0.2, n_normal)) + 2000
        high_n = close_n + rng.uniform(1.5, 3.0, n_normal)
        low_n = close_n - rng.uniform(1.5, 3.0, n_normal)

        # Low-vol bars
        close_l = np.ones(n_low) * close_n[-1]
        high_l = close_l + 0.005
        low_l = close_l - 0.005

        close = np.concatenate([close_n, close_l])
        high = np.concatenate([high_n, high_l])
        low = np.concatenate([low_n, low_l])

        df = pd.DataFrame(
            {
                "open": close,
                "high": high,
                "low": low,
                "close": close,
                "volume": 1000.0,
            },
            index=pd.date_range("2024-01-01", periods=n_normal + n_low, freq="1h", tz="UTC"),
        )
        regime = get_volatility_regime(df)
        assert regime == "LOW_VOL", f"Expected LOW_VOL, got {regime}"

    def test_atr_ratio_column_present(self) -> None:
        from regime.volatility import calculate_atr_ma

        df = _make_df(100)
        result = calculate_atr_ma(df)
        assert "ATR" in result.columns
        assert "ATR_MA" in result.columns
        assert "ATR_RATIO" in result.columns


# ── Session Regime ────────────────────────────────────────────────────────────

class TestSessionRegime:
    def test_london_session_detected(self) -> None:
        from regime.session import get_session

        GST = timezone(timedelta(hours=4))
        london_time = datetime(2024, 1, 15, 12, 0, tzinfo=GST)  # 12:00 GST
        assert get_session(london_time) == "LONDON"

    def test_ny_session_detected(self) -> None:
        from regime.session import get_session

        GST = timezone(timedelta(hours=4))
        ny_time = datetime(2024, 1, 15, 19, 30, tzinfo=GST)  # 19:30 GST
        assert get_session(ny_time) == "NY"

    def test_overlap_session_detected(self) -> None:
        from regime.session import get_session

        GST = timezone(timedelta(hours=4))
        overlap_time = datetime(2024, 1, 15, 17, 30, tzinfo=GST)  # 17:30 GST
        assert get_session(overlap_time) == "OVERLAP"

    def test_asia_session_trade_not_allowed(self) -> None:
        from regime.session import get_session_regime

        GST = timezone(timedelta(hours=4))
        asia_time = datetime(2024, 1, 15, 6, 0, tzinfo=GST)  # 06:00 GST
        with patch("regime.session._gst_now", return_value=asia_time):
            regime = get_session_regime()
        assert regime.trade_allowed is False

    def test_london_session_trade_allowed(self) -> None:
        from regime.session import get_session_regime

        GST = timezone(timedelta(hours=4))
        london_time = datetime(2024, 1, 15, 14, 0, tzinfo=GST)  # 14:00 GST
        with patch("regime.session._gst_now", return_value=london_time):
            regime = get_session_regime()
        assert regime.trade_allowed is True


# ── News Blackout ─────────────────────────────────────────────────────────────

class TestNewsBlackout:
    def test_event_within_30min_triggers_blackout(self) -> None:
        from regime.macro import is_news_blackout

        future_time = datetime.now(timezone.utc) + timedelta(minutes=20)
        mock_event = {
            "title": "NFP Non-Farm Payrolls",
            "impact": "HIGH",
            "currency": "USD",
            "date": future_time.strftime("%Y-%m-%dT%H:%M:%S+00:00"),
            "time": "",
        }

        with patch("regime.macro.fetch_news_calendar", return_value=[mock_event]):
            result = is_news_blackout()

        assert result is True

    def test_event_far_in_future_no_blackout(self) -> None:
        from regime.macro import is_news_blackout

        future_time = datetime.now(timezone.utc) + timedelta(hours=4)
        mock_event = {
            "title": "NFP Non-Farm Payrolls",
            "impact": "HIGH",
            "currency": "USD",
            "date": future_time.strftime("%Y-%m-%dT%H:%M:%S+00:00"),
            "time": "",
        }

        with patch("regime.macro.fetch_news_calendar", return_value=[mock_event]):
            result = is_news_blackout()

        assert result is False
