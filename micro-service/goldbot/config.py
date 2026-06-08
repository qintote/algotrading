"""Central configuration — all constants loaded from environment."""

import os
from dotenv import load_dotenv

load_dotenv()

# ── MT5 Connection ────────────────────────────────────────────────────────────
MT5_LOGIN: int = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD: str = os.getenv("MT5_PASSWORD", "")
MT5_SERVER: str = os.getenv("MT5_SERVER", "Exness-MT5Real8")

# ── Symbol ────────────────────────────────────────────────────────────────────
SYMBOL: str = os.getenv("SYMBOL", "XAUUSD")
SYMBOL_FALLBACK: str = "XAUUSDm"

# ── Risk Parameters ───────────────────────────────────────────────────────────
BASE_RISK_PCT: float = float(os.getenv("BASE_RISK_PCT", "1.5"))
MAX_RISK_PCT: float = float(os.getenv("MAX_RISK_PCT", "2.0"))
MIN_RISK_PCT: float = float(os.getenv("MIN_RISK_PCT", "0.5"))
MAX_DD_PCT: float = float(os.getenv("MAX_DD_PCT", "5.0"))
WARN_DD_PCT: float = float(os.getenv("WARN_DD_PCT", "3.0"))

# ── Trade Execution ───────────────────────────────────────────────────────────
MAGIC_NUMBER: int = int(os.getenv("MAGIC_NUMBER", "20240101"))
MAX_SPREAD: int = int(os.getenv("MAX_SPREAD", "50"))
SLIPPAGE: int = 10

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN: str = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Timeframes (MT5 constants — imported lazily to allow tests without MT5) ───
try:
    import MetaTrader5 as mt5  # type: ignore

    TIMEFRAME_DAILY = mt5.TIMEFRAME_D1
    TIMEFRAME_4H = mt5.TIMEFRAME_H4
    TIMEFRAME_HTF = mt5.TIMEFRAME_H1
    TIMEFRAME_LTF = mt5.TIMEFRAME_M15
except ImportError:
    # Allow config to load in test environments without MT5
    TIMEFRAME_DAILY = 16408
    TIMEFRAME_4H = 16388
    TIMEFRAME_HTF = 16385
    TIMEFRAME_LTF = 15

# ── Data ──────────────────────────────────────────────────────────────────────
BARS: int = 300

# ── Strategy Thresholds ───────────────────────────────────────────────────────
MIN_CONFLUENCE_SCORE: int = int(os.getenv("MIN_CONFLUENCE_SCORE", "60"))
ADX_STRONG_THRESHOLD: float = 25.0
ADX_WEAK_THRESHOLD: float = 20.0
ATR_HIGH_MULTIPLIER: float = 1.5
ATR_LOW_MULTIPLIER: float = 0.8
DEFAULT_SL_ATR_MULT: float = 1.5
DEFAULT_TP1_R: float = 1.0
DEFAULT_TP2_R: float = 2.0
DEFAULT_TP3_R: float = 3.0
BREAKEVEN_TRIGGER_R: float = 1.0
TRAIL_TRIGGER_R: float = 1.5
TRAIL_ATR_MULT: float = 1.0
BREAKEVEN_BUFFER_POINTS: int = 5

# ── News Filter ───────────────────────────────────────────────────────────────
NEWS_BLACKOUT_BEFORE_MIN: int = int(os.getenv("NEWS_BLACKOUT_BEFORE_MIN", "30"))
NEWS_BLACKOUT_AFTER_MIN: int = int(os.getenv("NEWS_BLACKOUT_AFTER_MIN", "15"))
NEWS_CACHE_FILE: str = "data/news_cache.json"
NEWS_CALENDAR_URL: str = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
HIGH_IMPACT_KEYWORDS: list[str] = [
    "NFP",
    "Non-Farm",
    "CPI",
    "Core PCE",
    "PCE",
    "FOMC",
    "Fed",
    "Federal Reserve",
    "GDP",
    "PPI",
    "Retail Sales",
    "COT",
    "Unemployment",
    "Interest Rate",
    "Monetary Policy",
]

# ── Session Times (GST = GMT+4) ───────────────────────────────────────────────
ASIA_START_HOUR: int = 3
ASIA_END_HOUR: int = 11
LONDON_START_HOUR: int = 11
LONDON_END_HOUR: int = 19
NY_START_HOUR: int = 17
NY_END_HOUR: int = 25  # 01:00 next day as 25
OVERLAP_START_HOUR: int = 17
OVERLAP_END_HOUR: int = 19

# ── Loop Intervals ────────────────────────────────────────────────────────────
FAST_LOOP_SECONDS: int = 30
SIGNAL_LOOP_SECONDS: int = 60
MAX_RECONNECT_ATTEMPTS: int = 3
RECONNECT_DELAY_SECONDS: int = 30

# ── Adaptive Sizing ───────────────────────────────────────────────────────────
ADAPTIVE_WIN_STREAK_UP: int = 2
ADAPTIVE_LOSS_STREAK_DOWN: int = 1
ADAPTIVE_LOSS_STREAK_REDUCE: int = 2
ADAPTIVE_LOSS_STREAK_WARN: int = 3
WIN_STREAK_MILESTONE: int = 5

# ── Position Limits ───────────────────────────────────────────────────────────
MAX_POSITIONS_PER_DIRECTION: int = 1
MAX_TOTAL_POSITIONS: int = 2
MAX_SCALE_IN_ENTRIES: int = 2
SCALE_IN_LOT_FRACTION: float = 0.5
MAX_FLOATING_LOSS_PCT: float = 3.0
