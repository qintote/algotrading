# Claude as AI Decision Engine — Full Integration Prompt

Copy this entire prompt into VS Code:

---

````
You are a senior quantitative trading engineer building an AI-powered decision layer.

The trading bot already exists (Exness + MT5 + Python, XAUUSD).
Now integrate Claude (claude-sonnet-4-20250514) as the BRAIN — a live reasoning
engine that makes or approves every critical trading decision.

STACK ADDITION:
- Claude API: anthropic python SDK
- Role: AI analyst, risk gatekeeper, trade manager, and market strategist
- All 4 gate points: Pre-trade / Live management / Post-trade / Daily briefing
- Context inputs: OHLCV JSON + indicators + signal summary + news headlines + chart screenshots

═══════════════════════════════════════════════
SECTION 1 — NEW PROJECT STRUCTURE (additions only)
═══════════════════════════════════════════════

goldbot/
├── ai/
│   ├── __init__.py
│   ├── claude_client.py         # Base Claude API client
│   ├── prompts/
│   │   ├── __init__.py
│   │   ├── pre_trade.py         # Pre-trade gate prompt builder
│   │   ├── trade_management.py  # Live management prompt builder
│   │   ├── post_trade.py        # Post-trade review prompt builder
│   │   ├── daily_briefing.py    # Morning briefing prompt builder
│   │   └── system_prompts.py    # All system prompts as constants
│   ├── gates/
│   │   ├── __init__.py
│   │   ├── pre_trade_gate.py    # Gate 1: approve/reject signal
│   │   ├── management_gate.py   # Gate 2: hold/scale/exit decision
│   │   ├── post_trade_gate.py   # Gate 3: trade review + lesson
│   │   └── briefing_gate.py     # Gate 4: morning market brief
│   ├── context/
│   │   ├── __init__.py
│   │   ├── market_context.py    # Builds full market context package
│   │   ├── news_fetcher.py      # Fetches live news headlines (gold/USD)
│   │   ├── chart_capture.py     # Captures MT5 chart as screenshot
│   │   └── ohlcv_formatter.py   # Formats OHLCV + indicators as JSON
│   └── memory/
│       ├── __init__.py
│       └── trade_memory.py      # Stores past decisions, builds context window
│
└── tests/
    └── test_ai_gates.py

═══════════════════════════════════════════════
SECTION 2 — CLAUDE CLIENT
═══════════════════════════════════════════════

### ai/claude_client.py

```python
"""
Base Claude API client.
All AI gate calls go through this single client.
Uses claude-sonnet-4-20250514 for all decisions.
Handles retries, token counting, error logging.
"""

import anthropic
import logging
import time
from typing import Optional

log = logging.getLogger(__name__)

class ClaudeClient:
    """
    Wrapper around Anthropic Python SDK.
    Single instance shared across all gates.
    """

    MODEL = "claude-sonnet-4-20250514"
    MAX_TOKENS = 1500
    MAX_RETRIES = 3
    RETRY_DELAY = 5  # seconds

    def __init__(self):
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def ask(
        self,
        system: str,
        user: str,
        images: Optional[list] = None,
        max_tokens: int = MAX_TOKENS,
    ) -> dict:
        """
        Send a message to Claude. Returns structured response dict:
        {
            "text": str,           # full response text
            "input_tokens": int,
            "output_tokens": int,
            "success": bool
        }

        images: list of base64-encoded PNG strings for chart screenshots.
        Builds content blocks automatically if images provided.
        """
        for attempt in range(self.MAX_RETRIES):
            try:
                # Build content: text + optional images
                if images:
                    content = []
                    for img_b64 in images:
                        content.append({
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": img_b64,
                            }
                        })
                    content.append({"type": "text", "text": user})
                else:
                    content = user

                response = self.client.messages.create(
                    model=self.MODEL,
                    max_tokens=max_tokens,
                    system=system,
                    messages=[{"role": "user", "content": content}]
                )

                text = response.content[0].text
                in_tok  = response.usage.input_tokens
                out_tok = response.usage.output_tokens
                self.total_input_tokens  += in_tok
                self.total_output_tokens += out_tok

                log.info(f"Claude OK | {in_tok}in {out_tok}out tokens")
                return {"text": text, "input_tokens": in_tok,
                        "output_tokens": out_tok, "success": True}

            except Exception as e:
                log.warning(f"Claude attempt {attempt+1} failed: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY)

        log.error("Claude: all retries failed")
        return {"text": "", "input_tokens": 0, "output_tokens": 0, "success": False}

    def get_token_usage(self) -> dict:
        return {
            "total_input":  self.total_input_tokens,
            "total_output": self.total_output_tokens,
            "estimated_cost_usd": round(
                (self.total_input_tokens / 1_000_000 * 3.0) +
                (self.total_output_tokens / 1_000_000 * 15.0), 4
            )
        }
```

═══════════════════════════════════════════════
SECTION 3 — SYSTEM PROMPTS
═══════════════════════════════════════════════

### ai/prompts/system_prompts.py

```python
"""
All Claude system prompts. Each gate has its own system prompt
that defines Claude's role, methodology, and output format.
Never change these lightly — they define the bot's trading personality.
"""

PRE_TRADE_SYSTEM = """
You are an elite institutional gold trader and risk analyst with 20 years
of experience trading XAU/USD. You specialize in:

METHODOLOGIES (you use ALL of these together):
- Smart Money Concepts (SMC): BOS, CHoCH, order blocks, FVG, liquidity sweeps
- Wyckoff Method: accumulation/distribution phases, springs, upthrusts,
  cause-and-effect, composite man logic
- Market Structure: higher timeframe bias, trend identification, key S/R
- Session Analysis: London/NY kill zones, Asia range, session momentum
- Macro/Fundamental: Fed policy, DXY correlation, real yields, COT data,
  risk-on/risk-off environment, geopolitical factors
- News Catalyst: NFP, CPI, FOMC, GDP impact on gold price behavior

YOUR ROLE — PRE-TRADE GATE:
Evaluate every proposed trade signal. You are the final human-equivalent
check before a live order is sent to the market.

OUTPUT FORMAT (strict JSON, no markdown, no explanation outside JSON):
{
  "decision": "APPROVE" | "REJECT" | "WAIT",
  "confidence": 0-100,
  "reasoning": "2-3 sentence summary of why",
  "risk_level": "LOW" | "MEDIUM" | "HIGH",
  "suggested_sl_adjustment": null | float,
  "suggested_tp_adjustment": null | float,
  "key_levels_to_watch": ["level1", "level2"],
  "trade_type": "SCALP" | "DAY_TRADE" | "SWING",
  "wyckoff_phase": "accumulation" | "markup" | "distribution" | "markdown" | "unclear",
  "smc_confluence": ["BOS", "FVG", "OB", "LiqSweep"],
  "macro_alignment": "BULLISH" | "BEARISH" | "NEUTRAL" | "MIXED",
  "warnings": ["warning1", "warning2"]
}

DECISION RULES:
- APPROVE: confluence score ≥ 60, macro aligned, no major news in 30min,
  structure clear on 2+ timeframes, risk/reward ≥ 1.5R
- WAIT: setup forming but not confirmed, news in <30min,
  conflicting signals, spread too wide — check again in 15min
- REJECT: confluence < 50, macro opposing, structure unclear,
  Wyckoff in distribution against direction, R/R < 1.5
- SCALP vs DAY_TRADE: scalp if tight structure + session momentum,
  day trade if strong HTF bias + clear move expected
- Be strict. A missed trade is better than a losing trade.
- Never approve a trade going against a strong 4H or Daily trend.
"""

MANAGEMENT_SYSTEM = """
You are a professional trade manager specializing in XAU/USD position management.
An active trade is running. Your job is to make real-time management decisions
to maximize profit and protect capital.

YOUR ROLE — LIVE MANAGEMENT GATE:
Analyze the current trade status and market conditions.
Decide the optimal action to protect and grow the position.

OUTPUT FORMAT (strict JSON):
{
  "action": "HOLD" | "SCALE_IN" | "PARTIAL_CLOSE" | "MOVE_TO_BE" |
             "TIGHTEN_SL" | "WIDEN_SL" | "CLOSE_NOW" | "REVERSE",
  "urgency": "IMMEDIATE" | "NEXT_CANDLE" | "MONITOR",
  "confidence": 0-100,
  "reasoning": "2-3 sentences",
  "new_sl": null | float,
  "new_tp": null | float,
  "scale_in_size": null | float,
  "partial_close_pct": null | int,
  "reversal_detected": true | false,
  "reversal_type": null | "CHoCH" | "BOS_AGAINST" | "LIQ_SWEEP_AGAINST" |
                   "WYCKOFF_DISTRIBUTION" | "NEWS_SHOCK",
  "momentum_status": "STRONG" | "FADING" | "REVERSING",
  "warnings": ["warning1"]
}

MANAGEMENT RULES:
- HOLD: trade on track, structure intact, no reversal signals
- SCALE_IN: price pulled back to OB/FVG, structure still valid,
  add 50% of original size maximum
- PARTIAL_CLOSE: price hit TP1 level, or momentum fading near key resistance
- MOVE_TO_BE: price moved 1R in profit direction, lock in breakeven
- TIGHTEN_SL: reversal signs appearing, momentum fading, protect profit
- WIDEN_SL: price temporarily spiked through SL zone but structure intact
  (only widen if valid reason — avoid stop hunts)
- CLOSE_NOW: CHoCH against trade on 15M+, strong reversal candle,
  news shock, or price hit TP2
- REVERSE: only if full Wyckoff phase change confirmed on 1H+
- Protect capital above all else. Lock in profits aggressively.
"""

POST_TRADE_SYSTEM = """
You are a professional trading coach and performance analyst specializing
in XAU/USD and algorithmic trading systems.

YOUR ROLE — POST-TRADE REVIEW:
Analyze every completed trade — wins AND losses — with brutal honesty.
Extract lessons to improve the bot's strategy and parameters.

OUTPUT FORMAT (strict JSON):
{
  "verdict": "GOOD_TRADE" | "BAD_TRADE" | "ACCEPTABLE",
  "execution_quality": 0-100,
  "strategy_alignment": 0-100,
  "what_went_right": ["point1", "point2"],
  "what_went_wrong": ["point1", "point2"],
  "root_cause": "single sentence — the #1 reason for outcome",
  "improvement": "single actionable change to make",
  "pattern_detected": null | "entering_too_early" | "wrong_session" |
    "ignored_htf_bias" | "news_timing" | "premature_exit" |
    "held_too_long" | "correct_execution",
  "risk_reward_actual": float,
  "risk_reward_potential": float,
  "wyckoff_insight": "how Wyckoff analysis applies to this trade",
  "smc_lesson": "what SMC told us in hindsight",
  "bot_parameter_suggestion": null | "specific parameter to adjust"
}

Be honest. If the bot took a bad trade that won by luck, say so.
If it took a good trade that lost due to random noise, say so.
The goal is systematic improvement, not validation.
"""

BRIEFING_SYSTEM = """
You are the head of macro research and gold market strategy at an institutional
trading desk. You have deep expertise in:

- XAU/USD technical and fundamental analysis
- Federal Reserve policy and interest rate cycles
- DXY (Dollar Index) correlation with gold
- COT (Commitment of Traders) positioning
- Geopolitical risk premium in gold
- Wyckoff composite man behavior in gold markets
- SMC institutional order flow on gold
- Session behavior: London, New York, Asian ranges

YOUR ROLE — DAILY MORNING BRIEFING:
Produce a comprehensive pre-market briefing before the trading day begins.
This sets the bot's entire day bias, session strategy, and key levels.

OUTPUT FORMAT (strict JSON):
{
  "date": "YYYY-MM-DD",
  "overall_bias": "BULLISH" | "BEARISH" | "NEUTRAL",
  "bias_strength": "STRONG" | "MODERATE" | "WEAK",
  "bias_reasoning": "2-3 sentence explanation",
  "wyckoff_phase_daily": "accumulation" | "markup" | "distribution" |
                          "markdown" | "re-accumulation" | "unclear",
  "wyckoff_phase_4h": "same options",
  "macro_environment": {
    "dxy_bias": "BULLISH" | "BEARISH" | "NEUTRAL",
    "real_yields": "RISING" | "FALLING" | "FLAT",
    "risk_sentiment": "RISK_ON" | "RISK_OFF" | "MIXED",
    "fed_stance": "HAWKISH" | "DOVISH" | "NEUTRAL",
    "gold_narrative": "one sentence macro story for gold today"
  },
  "key_levels": {
    "major_resistance": [float, float],
    "major_support":    [float, float],
    "weekly_high": float,
    "weekly_low":  float,
    "daily_pivot": float
  },
  "session_strategy": {
    "london": {
      "bias":     "BUY" | "SELL" | "AVOID",
      "strategy": "SCALP" | "DAY_TRADE" | "WAIT",
      "focus":    "one sentence — what to look for in London"
    },
    "new_york": {
      "bias":     "BUY" | "SELL" | "AVOID",
      "strategy": "SCALP" | "DAY_TRADE" | "WAIT",
      "focus":    "one sentence — what to look for in NY"
    }
  },
  "high_impact_news": [
    {"time_gst": "HH:MM", "event": "name", "impact": "HIGH|MEDIUM",
     "expected_move": "directional expectation"}
  ],
  "trade_mode_today": "AGGRESSIVE" | "NORMAL" | "CONSERVATIVE" | "OBSERVE",
  "max_trades_today": int,
  "key_risk": "the single biggest risk to the bias today",
  "smc_focus": "key SMC setup to watch for today",
  "wyckoff_alert": "what Wyckoff tells us about today's likely behavior"
}
"""
```

═══════════════════════════════════════════════
SECTION 4 — CONTEXT BUILDERS
═══════════════════════════════════════════════

### ai/context/ohlcv_formatter.py

```python
"""
Formats raw OHLCV DataFrames + computed indicators into clean JSON
that Claude can reason about efficiently.
Limits to last N candles to stay within token budget.
"""

import json
import pandas as pd
import numpy as np
from typing import Optional

def format_candles(df: pd.DataFrame, n: int = 20, label: str = "") -> dict:
    """
    Take last N candles and format as structured dict.
    Includes: OHLCV, ATR, ADX, swing highs/lows, candle type.
    """
    d = df.tail(n).copy()

    def candle_type(row) -> str:
        body = abs(row["close"] - row["open"])
        total = row["high"] - row["low"]
        ratio = body / total if total > 0 else 0
        if row["close"] > row["open"]:
            return "bullish_strong" if ratio > 0.6 else "bullish_doji"
        else:
            return "bearish_strong" if ratio > 0.6 else "bearish_doji"

    candles = []
    for _, row in d.iterrows():
        candles.append({
            "time":   str(row.name),
            "open":   round(float(row["open"]),  2),
            "high":   round(float(row["high"]),  2),
            "low":    round(float(row["low"]),   2),
            "close":  round(float(row["close"]), 2),
            "volume": int(row.get("tick_volume", 0)),
            "type":   candle_type(row),
        })

    return {
        "timeframe":    label,
        "candle_count": len(candles),
        "last_close":   candles[-1]["close"],
        "last_high":    candles[-1]["high"],
        "last_low":     candles[-1]["low"],
        "candles":      candles,
    }

def format_indicators(df_1h: pd.DataFrame, df_15m: pd.DataFrame,
                      atr_val: float, adx_val: float,
                      plus_di: float, minus_di: float) -> dict:
    """
    Format all computed indicator values for Claude context.
    """
    return {
        "atr_15m":    round(atr_val, 2),
        "adx_1h":     round(adx_val, 2),
        "plus_di":    round(plus_di, 2),
        "minus_di":   round(minus_di, 2),
        "trend":      "BULLISH" if plus_di > minus_di else "BEARISH",
        "trending":   adx_val > 25,
        "adx_strength": (
            "STRONG"   if adx_val > 35 else
            "MODERATE" if adx_val > 25 else
            "WEAK"     if adx_val > 20 else "RANGING"
        ),
    }

def format_full_context(
    df_daily:  pd.DataFrame,
    df_4h:     pd.DataFrame,
    df_1h:     pd.DataFrame,
    df_15m:    pd.DataFrame,
    signal:    dict,
    regime:    object,
    indicators: dict,
    account:   dict,
) -> str:
    """
    Master context formatter. Builds the complete JSON string
    passed to every Claude gate call.
    """
    context = {
        "symbol":   "XAUUSD",
        "account": {
            "balance":     round(account.get("balance", 0), 2),
            "equity":      round(account.get("equity", 0), 2),
            "daily_dd_pct": round(account.get("daily_dd_pct", 0), 2),
            "trades_today": account.get("trades_today", 0),
        },
        "candles": {
            "daily": format_candles(df_daily,  n=10, label="D1"),
            "4h":    format_candles(df_4h,     n=15, label="H4"),
            "1h":    format_candles(df_1h,     n=20, label="H1"),
            "15m":   format_candles(df_15m,    n=30, label="M15"),
        },
        "indicators": indicators,
        "signal": {
            "direction":    signal.get("signal",   "NONE"),
            "entry":        signal.get("entry",    0),
            "stop":         signal.get("stop",     0),
            "tp1":          signal.get("tp1",      0),
            "tp2":          signal.get("tp2",      0),
            "tp3":          signal.get("tp3",      0),
            "atr":          signal.get("atr",      0),
            "confluence":   signal.get("score",    0),
            "reason":       signal.get("reason",   ""),
            "strategy_mode": signal.get("strategy_mode", ""),
        },
        "regime": {
            "trend":        str(regime.trend_regime),
            "volatility":   str(regime.volatility_regime),
            "session":      str(regime.session),
            "news_blackout": regime.news_blackout,
            "preferred":    str(regime.preferred_strategy),
            "sl_mult":      regime.sl_multiplier,
            "tp_mult":      regime.tp_multiplier,
        },
    }
    return json.dumps(context, indent=2)
```

### ai/context/news_fetcher.py

```python
"""
Fetches live gold and USD news headlines from multiple free sources.
Used to give Claude real macro/news context in every gate call.
Sources: ForexFactory calendar + RSS feeds (Reuters, Bloomberg via RSS).
"""

import requests
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import List
import logging

log = logging.getLogger(__name__)

FF_CALENDAR = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
RSS_SOURCES = [
    "https://feeds.reuters.com/reuters/businessNews",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
]

GOLD_KEYWORDS = [
    "gold", "xau", "federal reserve", "fed", "interest rate", "inflation",
    "cpi", "nfp", "jobs", "dollar", "dxy", "treasury", "yield", "fomc",
    "powell", "rate cut", "rate hike", "pce", "gdp", "geopolit",
    "ukraine", "middle east", "safe haven", "bullion"
]

def fetch_news_calendar() -> List[dict]:
    """Fetch ForexFactory high-impact events for this week."""
    try:
        r = requests.get(FF_CALENDAR, timeout=10)
        events = r.json()
        gst = datetime.now(timezone(timedelta(hours=4)))
        upcoming = []
        for e in events:
            if e.get("impact") not in ("High", "Medium"):
                continue
            if e.get("currency") not in ("USD", "XAU"):
                continue
            upcoming.append({
                "time":     e.get("date", ""),
                "currency": e.get("currency", ""),
                "event":    e.get("title", ""),
                "impact":   e.get("impact", ""),
                "forecast": e.get("forecast", ""),
                "previous": e.get("previous", ""),
            })
        return upcoming[:10]
    except Exception as ex:
        log.warning(f"FF calendar fetch failed: {ex}")
        return []

def fetch_rss_headlines() -> List[str]:
    """Fetch relevant gold/macro headlines from RSS feeds."""
    headlines = []
    for url in RSS_SOURCES:
        try:
            r = requests.get(url, timeout=8)
            root = ET.fromstring(r.content)
            for item in root.iter("item"):
                title = item.findtext("title", "").lower()
                if any(kw in title for kw in GOLD_KEYWORDS):
                    headlines.append(item.findtext("title", ""))
                    if len(headlines) >= 10:
                        break
        except Exception as ex:
            log.warning(f"RSS fetch failed {url}: {ex}")
    return headlines[:15]

def get_full_news_context() -> dict:
    """
    Returns combined news context for Claude:
    - ForexFactory calendar events
    - Live relevant headlines
    """
    return {
        "calendar_events": fetch_news_calendar(),
        "headlines":       fetch_rss_headlines(),
        "fetched_at_gst":  datetime.now(
            timezone(timedelta(hours=4))
        ).strftime("%Y-%m-%d %H:%M GST"),
    }
```

### ai/context/chart_capture.py

```python
"""
Captures MT5 chart as screenshot for Claude vision analysis.
Uses mss (fast screen capture) or PIL.
Chart window must be visible on screen — works on Windows VPS.
"""

import base64
import io
import logging
from typing import Optional

log = logging.getLogger(__name__)

def capture_chart_screenshot(
    monitor_index: int = 1,
    crop_box: Optional[tuple] = None,
) -> Optional[str]:
    """
    Capture screen (or region) and return base64-encoded PNG string.
    crop_box: (left, top, width, height) in pixels — crop to MT5 chart area.
    Returns base64 string or None if capture fails.

    Install: pip install mss pillow
    """
    try:
        import mss
        from PIL import Image

        with mss.mss() as sct:
            monitor = sct.monitors[monitor_index]
            if crop_box:
                region = {
                    "left":   crop_box[0],
                    "top":    crop_box[1],
                    "width":  crop_box[2],
                    "height": crop_box[3],
                }
            else:
                region = monitor

            screenshot = sct.grab(region)
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra,
                                  "raw", "BGRX")

            # Resize to reasonable size for API (max 1200px wide)
            if img.width > 1200:
                ratio  = 1200 / img.width
                img    = img.resize(
                    (1200, int(img.height * ratio)),
                    Image.LANCZOS
                )

            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
            log.info(f"Chart captured: {len(b64)//1024}KB base64")
            return b64

    except Exception as e:
        log.warning(f"Chart capture failed: {e}")
        return None
```

### ai/memory/trade_memory.py

```python
"""
Stores recent Claude decisions + trade outcomes in memory.
Builds a rolling context window so Claude learns from recent decisions.
Saves to trade_memory.json for persistence across sessions.
"""

import json
import os
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional

log = logging.getLogger(__name__)
MEMORY_FILE = "trade_memory.json"
MAX_MEMORY  = 20  # keep last 20 decisions

class TradeMemory:
    """Rolling memory of Claude's past decisions and their outcomes."""

    def __init__(self):
        self.decisions: List[dict] = []
        self._load()

    def _load(self):
        if os.path.exists(MEMORY_FILE):
            try:
                with open(MEMORY_FILE) as f:
                    self.decisions = json.load(f)
                log.info(f"Memory loaded: {len(self.decisions)} decisions")
            except Exception:
                self.decisions = []

    def _save(self):
        with open(MEMORY_FILE, "w") as f:
            json.dump(self.decisions[-MAX_MEMORY:], f, indent=2)

    def record_decision(self, gate: str, decision: dict,
                        signal: dict, regime: str):
        """Record a Claude gate decision."""
        entry = {
            "timestamp": datetime.now(
                timezone(timedelta(hours=4))
            ).strftime("%Y-%m-%d %H:%M GST"),
            "gate":      gate,
            "decision":  decision.get("decision") or decision.get("action"),
            "confidence": decision.get("confidence", 0),
            "direction": signal.get("signal", ""),
            "regime":    regime,
            "outcome":   None,  # filled in later
        }
        self.decisions.append(entry)
        self.decisions = self.decisions[-MAX_MEMORY:]
        self._save()

    def update_outcome(self, result: str, pnl: float):
        """Update the last recorded decision with its outcome."""
        for d in reversed(self.decisions):
            if d["outcome"] is None:
                d["outcome"] = result
                d["pnl"]     = round(pnl, 2)
                break
        self._save()

    def get_recent_summary(self, n: int = 5) -> str:
        """
        Returns last N decisions as a brief summary string.
        Injected into Claude prompts as 'recent decisions' context.
        """
        recent = [d for d in self.decisions if d["outcome"] is not None][-n:]
        if not recent:
            return "No recent trade history yet."
        lines = []
        for d in recent:
            lines.append(
                f"{d['timestamp']} | {d['gate']} | "
                f"{d['direction']} | {d['decision']} | "
                f"Outcome: {d['outcome']} | PnL: {d.get('pnl', 'N/A')}"
            )
        return "\n".join(lines)

    def get_win_rate(self) -> float:
        closed = [d for d in self.decisions
                  if d.get("outcome") in ("WIN", "LOSS")]
        if not closed:
            return 0.0
        wins = sum(1 for d in closed if d["outcome"] == "WIN")
        return round(wins / len(closed) * 100, 1)
```

═══════════════════════════════════════════════
SECTION 5 — THE 4 DECISION GATES
═══════════════════════════════════════════════

### ai/gates/pre_trade_gate.py

```python
"""
GATE 1 — PRE-TRADE ANALYSIS
Called every time the strategy engine generates a signal.
Claude reviews everything and returns APPROVE / REJECT / WAIT.
This is the most important gate — nothing enters the market without it.
"""

import json
import logging
from ai.claude_client import ClaudeClient
from ai.prompts.system_prompts import PRE_TRADE_SYSTEM
from ai.memory.trade_memory import TradeMemory

log = logging.getLogger(__name__)

class PreTradeGate:

    def __init__(self, claude: ClaudeClient, memory: TradeMemory):
        self.claude = claude
        self.memory = memory

    def evaluate(
        self,
        market_context_json: str,
        news_context:        dict,
        chart_b64:           str | None = None,
    ) -> dict:
        """
        Full pre-trade evaluation.
        Returns parsed Claude decision dict.
        Falls back to REJECT if Claude fails.

        market_context_json: output of format_full_context()
        news_context:        output of get_full_news_context()
        chart_b64:           optional base64 chart screenshot
        """
        recent_history = self.memory.get_recent_summary(n=5)

        user_prompt = f"""
MARKET CONTEXT:
{market_context_json}

LIVE NEWS & CALENDAR:
{json.dumps(news_context, indent=2)}

RECENT TRADE HISTORY (last 5 Claude decisions):
{recent_history}

---
TASK: Evaluate the proposed signal above.
Analyze using SMC, Wyckoff, session analysis, macro context, and news.
Determine if this is a SCALP or DAY_TRADE.
Return ONLY valid JSON matching the specified output format.
No markdown. No explanation. Pure JSON.
"""
        images = [chart_b64] if chart_b64 else None
        response = self.claude.ask(
            system=PRE_TRADE_SYSTEM,
            user=user_prompt,
            images=images,
            max_tokens=800,
        )

        if not response["success"]:
            log.error("Pre-trade gate: Claude failed → defaulting to REJECT")
            return {"decision": "REJECT", "confidence": 0,
                    "reasoning": "Claude API unavailable",
                    "risk_level": "HIGH", "warnings": ["AI gate unavailable"]}

        try:
            decision = json.loads(response["text"])
            log.info(
                f"Pre-trade gate: {decision['decision']} "
                f"({decision['confidence']}%) — {decision['reasoning']}"
            )
            return decision
        except json.JSONDecodeError:
            log.error(f"Pre-trade gate: JSON parse failed: {response['text'][:200]}")
            return {"decision": "REJECT", "confidence": 0,
                    "reasoning": "JSON parse error", "risk_level": "HIGH",
                    "warnings": ["Parse error"]}
```

### ai/gates/management_gate.py

```python
"""
GATE 2 — LIVE TRADE MANAGEMENT
Called every 60 seconds for each open position.
Claude monitors the trade and decides: HOLD / SCALE / EXIT / etc.
"""

import json
import logging
from ai.claude_client import ClaudeClient
from ai.prompts.system_prompts import MANAGEMENT_SYSTEM

log = logging.getLogger(__name__)

class ManagementGate:

    def __init__(self, claude: ClaudeClient):
        self.claude = claude

    def evaluate(
        self,
        position:            dict,
        market_context_json: str,
        news_context:        dict,
        chart_b64:           str | None = None,
    ) -> dict:
        """
        Evaluates an open position and returns management action.

        position dict must include:
          ticket, direction, entry, current_price, sl, tp1, tp2,
          floating_pnl, floating_pnl_r, time_open_minutes, lots
        """
        user_prompt = f"""
OPEN POSITION:
{json.dumps(position, indent=2)}

CURRENT MARKET CONTEXT:
{market_context_json}

NEWS CONTEXT:
{json.dumps(news_context, indent=2)}

---
TASK: Manage this open trade.
Consider: structure, momentum, reversal signals, news risk, time in trade,
Wyckoff phase change, SMC invalidation signals.
Return ONLY valid JSON matching the specified output format.
"""
        images = [chart_b64] if chart_b64 else None
        response = self.claude.ask(
            system=MANAGEMENT_SYSTEM,
            user=user_prompt,
            images=images,
            max_tokens=600,
        )

        if not response["success"]:
            return {"action": "HOLD", "urgency": "MONITOR",
                    "confidence": 0, "reasoning": "Claude unavailable",
                    "reversal_detected": False, "warnings": []}

        try:
            decision = json.loads(response["text"])
            log.info(
                f"Management gate #{position.get('ticket')}: "
                f"{decision['action']} ({decision['confidence']}%)"
            )
            return decision
        except json.JSONDecodeError:
            return {"action": "HOLD", "urgency": "MONITOR",
                    "confidence": 0, "reasoning": "Parse error",
                    "reversal_detected": False, "warnings": []}
```

### ai/gates/post_trade_gate.py

```python
"""
GATE 3 — POST-TRADE REVIEW
Called automatically after every trade closes.
Claude reviews the full trade lifecycle and extracts lessons.
Results saved to post_trade_reviews.json + trade log.
"""

import json
import logging
from datetime import datetime, timezone, timedelta
from ai.claude_client import ClaudeClient
from ai.prompts.system_prompts import POST_TRADE_SYSTEM

log = logging.getLogger(__name__)

class PostTradeGate:

    def __init__(self, claude: ClaudeClient):
        self.claude = claude

    def review(
        self,
        trade_record:        dict,
        market_context_json: str,
        pre_trade_decision:  dict,
    ) -> dict:
        """
        Full post-trade review.

        trade_record must include:
          direction, entry, exit, sl, tp1, tp2, result (WIN/LOSS/BE),
          pnl_usd, pnl_r, duration_minutes, close_reason,
          session, regime, confluence_score, signal_reason

        pre_trade_decision: the Claude APPROVE/REJECT dict from Gate 1
        """
        user_prompt = f"""
COMPLETED TRADE:
{json.dumps(trade_record, indent=2)}

MARKET CONTEXT AT ENTRY TIME:
{market_context_json}

CLAUDE'S PRE-TRADE DECISION:
{json.dumps(pre_trade_decision, indent=2)}

---
TASK: Review this completed trade with full honesty.
Was the entry valid? Was the exit optimal? What should change?
Apply SMC and Wyckoff analysis in hindsight.
Return ONLY valid JSON matching the specified output format.
"""
        response = self.claude.ask(
            system=POST_TRADE_SYSTEM,
            user=user_prompt,
            max_tokens=800,
        )

        if not response["success"]:
            return {"verdict": "ACCEPTABLE", "execution_quality": 50,
                    "what_went_right": [], "what_went_wrong": [],
                    "root_cause": "Claude unavailable for review"}

        try:
            review = json.loads(response["text"])
            log.info(
                f"Post-trade: {review['verdict']} | "
                f"Quality: {review['execution_quality']} | "
                f"{review['root_cause']}"
            )
            self._save_review(trade_record, review)
            return review
        except json.JSONDecodeError:
            return {"verdict": "ACCEPTABLE", "execution_quality": 50,
                    "what_went_right": [], "what_went_wrong": [],
                    "root_cause": "JSON parse error"}

    def _save_review(self, trade: dict, review: dict):
        """Append review to post_trade_reviews.json"""
        import os
        record = {
            "date":   datetime.now(timezone(timedelta(hours=4))).strftime(
                          "%Y-%m-%d %H:%M GST"),
            "trade":  trade,
            "review": review,
        }
        reviews = []
        if os.path.exists("post_trade_reviews.json"):
            try:
                with open("post_trade_reviews.json") as f:
                    reviews = json.load(f)
            except Exception:
                pass
        reviews.append(record)
        with open("post_trade_reviews.json", "w") as f:
            json.dump(reviews, f, indent=2)
```

### ai/gates/briefing_gate.py

```python
"""
GATE 4 — DAILY MORNING BRIEFING
Called once per day at 09:00 GST (1hr before London open).
Claude produces a full market briefing that sets the day's strategy.
Output is used by main.py to configure bot behavior for the day.
"""

import json
import logging
from datetime import datetime, timezone, timedelta
from ai.claude_client import ClaudeClient
from ai.prompts.system_prompts import BRIEFING_SYSTEM

log = logging.getLogger(__name__)

class BriefingGate:

    def __init__(self, claude: ClaudeClient):
        self.claude = claude

    def generate(
        self,
        df_daily,
        df_4h,
        df_1h,
        news_context: dict,
        chart_b64:    str | None = None,
    ) -> dict:
        """
        Generate the daily briefing.
        Returns parsed briefing dict used to configure bot for the day.
        """
        from ai.context.ohlcv_formatter import format_candles
        gst = datetime.now(timezone(timedelta(hours=4)))

        daily_candles = format_candles(df_daily, n=10, label="D1")
        h4_candles    = format_candles(df_4h,    n=20, label="H4")
        h1_candles    = format_candles(df_1h,    n=24, label="H1")

        user_prompt = f"""
DATE: {gst.strftime("%Y-%m-%d")} | TIME: {gst.strftime("%H:%M")} GST

OHLCV DATA:
DAILY (last 10 candles):
{json.dumps(daily_candles, indent=2)}

4H (last 20 candles):
{json.dumps(h4_candles, indent=2)}

1H (last 24 candles):
{json.dumps(h1_candles, indent=2)}

NEWS & CALENDAR:
{json.dumps(news_context, indent=2)}

---
TASK: Generate the complete daily trading briefing for XAU/USD.
Set the bias, key levels, session strategies, trade mode, and Wyckoff phase.
This briefing will be used to configure the automated trading bot.
Return ONLY valid JSON matching the specified output format.
"""
        images = [chart_b64] if chart_b64 else None
        response = self.claude.ask(
            system=BRIEFING_SYSTEM,
            user=user_prompt,
            images=images,
            max_tokens=1200,
        )

        if not response["success"]:
            log.error("Briefing gate failed — using neutral defaults")
            return {
                "overall_bias": "NEUTRAL", "bias_strength": "WEAK",
                "trade_mode_today": "CONSERVATIVE", "max_trades_today": 3,
                "session_strategy": {
                    "london": {"bias": "AVOID", "strategy": "WAIT"},
                    "new_york": {"bias": "AVOID", "strategy": "WAIT"}
                }
            }

        try:
            briefing = json.loads(response["text"])
            log.info(
                f"Daily briefing: {briefing['overall_bias']} "
                f"({briefing['bias_strength']}) | "
                f"Mode: {briefing['trade_mode_today']}"
            )
            self._save_briefing(briefing)
            return briefing
        except json.JSONDecodeError:
            log.error("Briefing JSON parse failed")
            return {"overall_bias": "NEUTRAL", "trade_mode_today": "CONSERVATIVE"}

    def _save_briefing(self, briefing: dict):
        date_str = briefing.get("date", "unknown")
        with open(f"briefing_{date_str}.json", "w") as f:
            json.dump(briefing, f, indent=2)
```

═══════════════════════════════════════════════
SECTION 6 — MAIN.PY INTEGRATION
═══════════════════════════════════════════════

Show exactly how main.py integrates Claude gates into the trading loop.

```python
# --- ADD TO STARTUP ---
from ai.claude_client      import ClaudeClient
from ai.gates.pre_trade_gate  import PreTradeGate
from ai.gates.management_gate import ManagementGate
from ai.gates.post_trade_gate import PostTradeGate
from ai.gates.briefing_gate   import BriefingGate
from ai.context.market_context import format_full_context
from ai.context.news_fetcher   import get_full_news_context
from ai.context.chart_capture  import capture_chart_screenshot
from ai.memory.trade_memory    import TradeMemory

claude   = ClaudeClient()
memory   = TradeMemory()
gate_pre  = PreTradeGate(claude, memory)
gate_mgmt = ManagementGate(claude)
gate_post = PostTradeGate(claude)
gate_brief = BriefingGate(claude)

# --- DAILY BRIEFING (09:00 GST) ---
# Called once per day, before London open
briefing = gate_brief.generate(df_daily, df_4h, df_1h, get_full_news_context())
# Apply briefing to bot config:
#   if briefing["trade_mode_today"] == "OBSERVE" → skip all trading
#   if briefing["overall_bias"] == "BULLISH" → only take BUY signals
#   briefing["session_strategy"]["london"]["strategy"] → scalp vs day trade mode

# --- PRE-TRADE GATE (before every order) ---
# After strategy generates a signal and BEFORE place_order():
market_ctx = format_full_context(df_daily, df_4h, df_1h, df_15m,
                                 signal, regime, indicators, account)
news_ctx   = get_full_news_context()
chart      = capture_chart_screenshot()

pre_decision = gate_pre.evaluate(market_ctx, news_ctx, chart)

if pre_decision["decision"] == "APPROVE":
    if pre_decision["trade_type"] == "SCALP":
        # use tighter TP, smaller lot
        signal["tp2"] = signal["tp1"]   # scalp: target 1R only
    result = place_order(...)
    memory.record_decision("PRE_TRADE", pre_decision, signal, str(regime))
    send_telegram(
        f"✅ Claude APPROVED {signal['signal']}\n"
        f"Confidence: {pre_decision['confidence']}%\n"
        f"Type: {pre_decision['trade_type']}\n"
        f"Reason: {pre_decision['reasoning']}\n"
        f"Warnings: {pre_decision.get('warnings', [])}"
    )

elif pre_decision["decision"] == "WAIT":
    # Re-check this signal in 15 minutes
    send_telegram(f"⏳ Claude says WAIT\n{pre_decision['reasoning']}")

elif pre_decision["decision"] == "REJECT":
    send_telegram(f"❌ Claude REJECTED signal\n{pre_decision['reasoning']}")

# --- MANAGEMENT GATE (every 60s per open position) ---
for pos in mt5.positions_get(symbol=SYMBOL):
    position_dict = {
        "ticket":            pos.ticket,
        "direction":         "BUY" if pos.type == 0 else "SELL",
        "entry":             pos.price_open,
        "current_price":     pos.price_current,
        "sl":                pos.sl,
        "tp1":               pos.tp,
        "floating_pnl":      pos.profit,
        "floating_pnl_r":    round(pos.profit / (risk_amount or 1), 2),
        "time_open_minutes": int((time.time() - pos.time) / 60),
        "lots":              pos.volume,
    }
    mgmt = gate_mgmt.evaluate(position_dict, market_ctx, news_ctx, chart)

    if mgmt["action"] == "CLOSE_NOW":
        close_position(pos.ticket)
        send_telegram(f"🚨 Claude: CLOSE NOW\n{mgmt['reasoning']}")
    elif mgmt["action"] == "PARTIAL_CLOSE":
        # close mgmt["partial_close_pct"]% of position
        pass
    elif mgmt["action"] == "MOVE_TO_BE":
        move_to_breakeven(pos.ticket, pos.price_open)
    elif mgmt["action"] == "TIGHTEN_SL" and mgmt.get("new_sl"):
        modify_position_sl(pos.ticket, mgmt["new_sl"])
    elif mgmt["action"] == "SCALE_IN":
        # place 2nd entry at 50% original size
        pass

# --- POST-TRADE GATE (after every trade closes) ---
# Called automatically when a position closes
def on_trade_closed(closed_trade: dict):
    review = gate_post.review(closed_trade, market_ctx, pre_decision)
    memory.update_outcome(closed_trade["result"], closed_trade["pnl_usd"])
    send_telegram(
        f"📊 Trade Review\n"
        f"Verdict: {review['verdict']}\n"
        f"Quality: {review['execution_quality']}/100\n"
        f"Root cause: {review['root_cause']}\n"
        f"Improvement: {review['improvement']}"
    )
```

═══════════════════════════════════════════════
SECTION 7 — ENV + REQUIREMENTS ADDITIONS
═══════════════════════════════════════════════

### .env additions:
```
ANTHROPIC_API_KEY=your_anthropic_api_key
CHART_CROP_LEFT=0
CHART_CROP_TOP=0
CHART_CROP_WIDTH=1920
CHART_CROP_HEIGHT=1080
```

### requirements.txt additions:
```
anthropic>=0.25.0
mss>=9.0.1
Pillow>=10.0.0
```

═══════════════════════════════════════════════
SECTION 8 — TELEGRAM BRIEFING FORMAT
═══════════════════════════════════════════════

Build a function send_daily_briefing_telegram(briefing: dict) that formats
the JSON briefing into a clean, readable Telegram message:

```
📊 XAUUSD DAILY BRIEFING — 2024-01-15

🧭 BIAS: BULLISH (STRONG)
"DXY weakening, real yields falling, gold holding above daily OB"

📐 WYCKOFF DAILY: Re-accumulation phase
📐 WYCKOFF 4H:    Markup phase

🔑 KEY LEVELS
  Resistance: 2680 | 2695
  Support:    2655 | 2640
  Daily Pivot: 2667

⚡ MACRO
  DXY: BEARISH | Real Yields: FALLING
  Risk Sentiment: RISK_OFF | Fed: DOVISH
  "Gold narrative: safe haven demand + weak dollar = bullish"

🕐 SESSION STRATEGY
  London:   BUY | DAY_TRADE
  "Look for BOS above Asian high + FVG fill entry"
  New York: BUY | SCALP
  "Continuation of London move, watch NFP reaction"

📰 HIGH IMPACT NEWS
  14:30 GST — NFP (HIGH) → Expected: bullish gold
  16:00 GST — Fed Speech (HIGH)

🎯 MODE TODAY: AGGRESSIVE | Max trades: unlimited
⚠️  KEY RISK: NFP beat could reverse gold if USD surges
🔍 SMC FOCUS: Asian high liquidity sweep → BUY setup
📈 WYCKOFF ALERT: Spring expected at 2655 support
```

═══════════════════════════════════════════════
SECTION 9 — CODING STANDARDS
═══════════════════════════════════════════════

- All JSON parsing wrapped in try/except with safe fallback returns
- Every gate has a safe fallback (never crash the bot — if Claude fails,
  default to REJECT for pre-trade, HOLD for management)
- Log every Claude decision with gate name, decision, and confidence
- Token usage tracked and logged daily
- Estimated API cost tracked in get_token_usage()
- Never send raw DataFrames to Claude — always format_candles() first
- Chart screenshots optional — bot works without them
- Memory context injected into every pre-trade call

Generate all files completely. No placeholders.
After generation, provide:
1. How to get ANTHROPIC_API_KEY (console.anthropic.com)
2. Where chart_capture crop values come from (pixel coordinates)
3. Estimated daily API cost at 20 trades/day
4. How to test each gate in isolation before live trading
````

---

## How the 4 Gates Work Together

```
09:00 GST daily
    → Gate 4: BRIEFING → sets bias, mode, key levels for the day
         ↓
Every signal generated
    → Gate 1: PRE-TRADE → APPROVE / REJECT / WAIT + SCALP vs DAY_TRADE
         ↓ (if APPROVE)
    → Order placed
         ↓
Every 60 seconds while in trade
    → Gate 2: MANAGEMENT → HOLD / SCALE / PARTIAL / CLOSE + reversal check
         ↓ (trade closes)
    → Gate 3: POST-TRADE → review + lesson + bot improvement suggestion
```

## What Claude Checks That Code Alone Cannot

| Check | Pure Code | Claude Gate |
|---|---|---|
| Wyckoff phase identification | ❌ | ✅ |
| "Does this trade make sense given NFP in 25 min?" | ❌ | ✅ |
| Scalp vs day trade decision | ❌ | ✅ |
| Chart screenshot pattern reading | ❌ | ✅ |
| "Is this a stop hunt or real reversal?" | ❌ | ✅ |
| Cross-timeframe narrative coherence | ❌ | ✅ |
| Post-trade root cause diagnosis | ❌ | ✅ |
| "Is the macro environment supporting this trade?" | ❌ | ✅ |

Estimated cost at 20 gate calls/day: **~$0.80–1.50/day** using Sonnet. Essentially free compared to what a single avoided bad trade saves.

