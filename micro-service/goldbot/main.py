"""GoldBot — main orchestration loop.

Startup:
    python main.py

Loop structure:
    FAST LOOP  (every 30s): position monitoring + drawdown update
    SIGNAL LOOP (every 60s, kill zone only): regime → signal → entry
    DAILY RESET (midnight GST): drawdown reset + daily report + Telegram summary
"""

import logging
import sys
import time
from datetime import datetime, timezone, timedelta

from logger.runtime_log import setup_logger

setup_logger()  # Must be first — configures logging before any imports

logger = logging.getLogger(__name__)

import MetaTrader5 as mt5  # type: ignore

from config import (
    SYMBOL,
    MAGIC_NUMBER,
    FAST_LOOP_SECONDS,
    SIGNAL_LOOP_SECONDS,
    MAX_RECONNECT_ATTEMPTS,
    TIMEFRAME_DAILY,
    TIMEFRAME_4H,
    TIMEFRAME_HTF,
    TIMEFRAME_LTF,
)
from core.connection import connect, reconnect, get_active_symbol
from core.data import fetch_ohlcv, get_current_price
from core.account import get_account_snapshot, get_equity, get_balance, get_floating_pnl
from core.execution import close_all_positions

from regime.detector import detect_regime
from regime.macro import is_news_blackout, get_next_news_event
from regime.volatility import get_current_atr

from strategy.signal import generate_signal

from trade_management.entry_manager import EntryManager
from trade_management.exit_manager import ExitManager
from trade_management.breakeven import BreakevenManager
from trade_management.trailing_stop import TrailingStopManager
from trade_management.reversal_detector import ReversalDetector
from trade_management.position_monitor import PositionMonitor

from risk.sizing import calculate_lot_size
from risk.adaptive_sizing import AdaptiveSizer
from risk.drawdown import DrawdownManager

from filters.killzone import is_kill_zone
from filters.spread import is_spread_acceptable
from filters.weekend import is_weekend
from filters.trade_limit import TradeFilter

from alerts.telegram import send_message, send_trade_alert, send_daily_summary
from logger.trade_log import TradeLogger
from dashboard.report_generator import generate_daily_report

GST = timezone(timedelta(hours=4))


def _midnight_reset(
    drawdown: DrawdownManager,
    adaptive: AdaptiveSizer,
    trade_logger: TradeLogger,
    symbol: str,
) -> None:
    """Run end-of-day reset tasks."""
    balance = get_balance()
    drawdown.reset_daily(balance)
    adaptive.reset()

    today = datetime.now(tz=GST).strftime("%Y-%m-%d")
    stats = trade_logger.get_summary_stats(trade_logger.get_today_trades())
    stats["date"] = today
    stats["balance"] = balance

    send_daily_summary(stats)
    generate_daily_report()
    logger.info("Daily reset complete — new balance=%.2f", balance)


def main() -> None:
    """Entry point — initializes all components and runs the main loop."""

    # ── Connect ───────────────────────────────────────────────────────────────
    logger.info("Starting GoldBot…")
    if not connect():
        logger.critical("Cannot connect to MT5 — exiting")
        sys.exit(1)

    symbol = get_active_symbol()
    if symbol is None:
        logger.critical("Symbol not found — check broker settings")
        mt5.shutdown()
        sys.exit(1)

    logger.info("Active symbol: %s", symbol)

    # ── Initialize managers ───────────────────────────────────────────────────
    trade_logger = TradeLogger()
    drawdown = DrawdownManager()
    adaptive = AdaptiveSizer()
    entry_mgr = EntryManager()
    exit_mgr = ExitManager()
    be_mgr = BreakevenManager()
    trail_mgr = TrailingStopManager()
    reversal = ReversalDetector()
    trade_filter = TradeFilter()
    position_monitor = PositionMonitor(
        entry_mgr=entry_mgr,
        exit_mgr=exit_mgr,
        be_mgr=be_mgr,
        trail_mgr=trail_mgr,
        reversal_detector=reversal,
        trade_logger=trade_logger,
    )

    # Initial drawdown baseline
    snap = get_account_snapshot()
    if snap:
        drawdown.reset_daily(snap.balance)

    send_message(
        f"🤖 <b>GoldBot Online</b>\n"
        f"Symbol: {symbol} | Balance: {snap.balance:.2f if snap else 'N/A'}\n"
        "XAUUSD SMC + Regime Engine"
    )

    # ── Loop state ────────────────────────────────────────────────────────────
    last_signal_check = 0.0
    last_day = datetime.now(tz=GST).strftime("%Y-%m-%d")

    logger.info("Main loop starting…")

    while True:
        try:
            now = time.time()
            today = datetime.now(tz=GST).strftime("%Y-%m-%d")

            # ── Daily reset at midnight GST ───────────────────────────────────
            if today != last_day:
                _midnight_reset(drawdown, adaptive, trade_logger, symbol)
                last_day = today

            # ── FAST LOOP (every 30s): position management ────────────────────
            equity = get_equity()
            drawdown.update(equity)

            if drawdown.is_kill_switch_triggered():
                closed = close_all_positions(symbol)
                if closed > 0:
                    logger.warning("Kill switch: closed %d positions", closed)
                time.sleep(FAST_LOOP_SECONDS)
                continue

            # Fetch LTF data once per fast loop (needed for position monitor)
            df_15m = fetch_ohlcv(symbol, TIMEFRAME_LTF)
            df_1h = fetch_ohlcv(symbol, TIMEFRAME_HTF)

            if df_15m is not None and df_1h is not None:
                atr = get_current_atr(df_15m)
                position_monitor.monitor_all(symbol, df_15m, df_1h, atr)

            # ── SIGNAL LOOP (every 60s, kill zone only) ───────────────────────
            if now - last_signal_check >= SIGNAL_LOOP_SECONDS:
                last_signal_check = now

                # Pre-signal gates
                if is_weekend():
                    logger.debug("Weekend — signal loop skipped")
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                if not is_kill_zone():
                    logger.debug("Outside kill zone — signal loop skipped")
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                if is_news_blackout():
                    next_news = get_next_news_event()
                    event_name = next_news.get("title", "event") if next_news else "event"
                    logger.info("News blackout: %s — skipping", event_name)
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                if not is_spread_acceptable(symbol):
                    logger.info("Spread too wide — skipping signal")
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                floating_pnl = get_floating_pnl(symbol)
                if not trade_filter.can_open_trade(
                    "BUY",  # direction checked per signal below
                    drawdown.get_dd_pct(),
                    floating_pnl,
                    symbol,
                ):
                    logger.debug("Trade gate: %s", trade_filter.get_block_reason())
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                # Fetch all timeframes
                df_daily = fetch_ohlcv(symbol, TIMEFRAME_DAILY)
                df_4h = fetch_ohlcv(symbol, TIMEFRAME_4H)
                df_1h_sig = fetch_ohlcv(symbol, TIMEFRAME_HTF)
                df_15m_sig = fetch_ohlcv(symbol, TIMEFRAME_LTF)

                if any(df is None for df in (df_daily, df_4h, df_1h_sig, df_15m_sig)):
                    logger.warning("Missing OHLCV data — skipping signal check")
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                # Detect regime
                regime = detect_regime(df_1h_sig, df_15m_sig)

                if not regime.trade_allowed:
                    logger.info("Regime gate: %s", regime.reason)
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                # Generate signal
                signal = generate_signal(df_daily, df_4h, df_1h_sig, df_15m_sig, regime)

                if signal["signal"] == "NONE":
                    logger.debug("No valid signal: %s", signal["reason"])
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                if signal["score"] < regime.confluence_threshold:
                    logger.info(
                        "Score %d < threshold %d — skipping",
                        signal["score"], regime.confluence_threshold,
                    )
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                # Final direction-specific trade gate check
                if not trade_filter.can_open_trade(
                    signal["signal"],
                    drawdown.get_dd_pct(),
                    floating_pnl,
                    symbol,
                ):
                    logger.info("Direction gate: %s", trade_filter.get_block_reason())
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                # Calculate lot size
                tick = mt5.symbol_info_tick(symbol)
                if tick is None:
                    time.sleep(FAST_LOOP_SECONDS)
                    continue

                price = tick.ask if signal["signal"] == "BUY" else tick.bid
                stop_distance = abs(price - signal["stop"])

                risk_pct = adaptive.get_current_risk_pct()
                dd_lot_mult = drawdown.get_lot_multiplier()
                regime_lot_mult = regime.lot_multiplier

                base_lot = calculate_lot_size(symbol, stop_distance, risk_pct)
                final_lot = round(base_lot * dd_lot_mult * regime_lot_mult, 2)
                final_lot = max(final_lot, 0.01)

                # Place order
                ticket = entry_mgr.primary_entry(signal, final_lot, symbol)

                if ticket:
                    drawdown.increment_trade_count()
                    trade_logger.log_entry(ticket, signal, final_lot, price, regime)
                    send_trade_alert(signal, final_lot, ticket)
                    logger.info(
                        "Trade placed: ticket=%d %s %.2f lots score=%d",
                        ticket, signal["signal"], final_lot, signal["score"],
                    )

            time.sleep(FAST_LOOP_SECONDS)

        except KeyboardInterrupt:
            logger.info("KeyboardInterrupt — shutting down GoldBot")
            send_message("🛑 GoldBot stopped by user")
            break

        except Exception as exc:
            logger.error("Main loop exception: %s", exc, exc_info=True)
            send_message(f"⚠️ GoldBot error: {exc}")

            # Attempt reconnect if MT5 connection lost
            from core.connection import is_connected
            if not is_connected():
                logger.warning("MT5 disconnected — attempting reconnect…")
                if not reconnect(MAX_RECONNECT_ATTEMPTS):
                    logger.critical("Reconnect failed — exiting")
                    send_message("⛔ GoldBot: MT5 reconnect failed — shutting down")
                    break

            time.sleep(FAST_LOOP_SECONDS)

    mt5.shutdown()
    logger.info("GoldBot shutdown complete.")


if __name__ == "__main__":
    main()
