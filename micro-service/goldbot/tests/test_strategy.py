"""Tests for the SMC strategy components."""

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


def _ohlcv(n: int = 100, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = np.cumsum(rng.normal(0.2, 1.0, n)) + 2000
    high = close + rng.uniform(0.2, 2.0, n)
    low = close - rng.uniform(0.2, 2.0, n)
    open_ = close + rng.uniform(-0.5, 0.5, n)
    idx = pd.date_range("2024-01-01", periods=n, freq="15min", tz="UTC")
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": 500.0}, index=idx)


class TestBOS:
    def test_bos_returns_required_keys(self) -> None:
        from strategy.structure import detect_bos

        df = _ohlcv()
        result = detect_bos(df)
        assert "bull" in result
        assert "bear" in result
        assert "level" in result

    def test_bos_bull_not_both_bull_and_bear(self) -> None:
        from strategy.structure import detect_bos

        df = _ohlcv()
        result = detect_bos(df)
        # Cannot be both bullish AND bearish simultaneously
        assert not (result["bull"] and result["bear"])


class TestFVG:
    def test_fvg_returns_required_keys(self) -> None:
        from strategy.fvg import detect_fvg

        df = _ohlcv()
        result = detect_fvg(df)
        assert "bull_fvg" in result
        assert "bear_fvg" in result
        assert "fvg_top" in result
        assert "fvg_bottom" in result

    def test_fvg_top_greater_than_bottom(self) -> None:
        from strategy.fvg import detect_fvg

        df = _ohlcv()
        result = detect_fvg(df)
        if result["bull_fvg"] or result["bear_fvg"]:
            assert result["fvg_top"] >= result["fvg_bottom"]

    def test_price_in_fvg_returns_bool(self) -> None:
        from strategy.fvg import detect_fvg, price_in_fvg

        df = _ohlcv()
        fvg = detect_fvg(df)
        result = price_in_fvg(2000.0, fvg)
        assert isinstance(result, bool)


class TestOrderBlock:
    def test_ob_returns_required_keys(self) -> None:
        from strategy.orderblock import detect_order_block

        df = _ohlcv()
        result = detect_order_block(df)
        for key in ("bull_ob", "bear_ob", "ob_top", "ob_bottom", "ob_mid"):
            assert key in result

    def test_ob_top_greater_than_bottom(self) -> None:
        from strategy.orderblock import detect_order_block

        df = _ohlcv()
        result = detect_order_block(df)
        if result["bull_ob"] or result["bear_ob"]:
            assert result["ob_top"] >= result["ob_bottom"]


class TestLiquiditySweep:
    def test_sweep_returns_required_keys(self) -> None:
        from strategy.liquidity import detect_liquidity_sweep

        df = _ohlcv()
        result = detect_liquidity_sweep(df)
        assert "swept_high" in result
        assert "swept_low" in result
        assert "sweep_level" in result

    def test_sweep_not_both_high_and_low(self) -> None:
        from strategy.liquidity import detect_liquidity_sweep

        df = _ohlcv()
        result = detect_liquidity_sweep(df)
        assert not (result["swept_high"] and result["swept_low"])


class TestConfluenceScore:
    def test_score_between_0_and_100(self) -> None:
        from strategy.confluence import get_confluence_score
        from regime.detector import RegimeState

        df = _ohlcv(300)
        mock_regime = RegimeState(
            trend_regime="STRONG_TREND",
            volatility_regime="NORMAL_VOL",
            session="LONDON",
            news_blackout=False,
            next_news=None,
            trade_allowed=True,
            sl_multiplier=1.5,
            tp_multiplier=2.0,
            lot_multiplier=1.0,
            confluence_threshold=60,
            preferred_strategy="TREND",
            reason="STRONG_TREND | NORMAL_VOL | LONDON",
            current_atr=1.5,
        )

        score, breakdown = get_confluence_score(df, df, df, df, mock_regime)
        assert 0 <= score <= 100
        assert isinstance(breakdown, dict)
