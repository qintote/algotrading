# GoldBot — Automated XAU/USD Trading Bot

A production-ready, modular algorithmic trading bot for XAU/USD (Gold) built on MetaTrader 5 and Exness, implementing Smart Money Concepts (SMC) with a 4-component regime detection engine.

---

## Features

| Feature | Details |
|---|---|
| **Broker** | Exness via MetaTrader 5 |
| **Symbol** | XAUUSD (auto-detects XAUUSDm) |
| **Strategy** | SMC — BOS, CHoCH, FVG, Order Blocks, Liquidity Sweeps |
| **Regime Engine** | ADX trend + ATR volatility + Session + News blackout |
| **Risk** | Fixed-fractional 1.5% base, Kelly-lite adaptive sizing |
| **Kill Switch** | 5% daily drawdown → close all + block new trades |
| **Trade Mgmt** | Breakeven at 1R, trail at 1.5R, 50% close at TP1 |
| **News Filter** | ForexFactory calendar — 30min pre / 15min post blackout |
| **Alerts** | Telegram — every entry, TP1, TP2, SL, daily summary |
| **Dashboard** | HTML trade journal with equity curve + heatmap |
| **Platform** | Bot runs on **Windows** (MT5 requirement). Dev/tests on macOS/Linux. |

---

## Prerequisites

| Requirement | Notes |
|---|---|
| **Windows PC or VM** | MetaTrader5 Python API is Windows-only |
| **MetaTrader 5 terminal** | Install from Exness and log in |
| **Python 3.11+** | [python.org](https://www.python.org/downloads/) |
| **Exness account** | Demo or live — MT5 login credentials |
| **Telegram bot** | Create via [@BotFather](https://t.me/BotFather) |

---

## Quick Start

### 1. Clone / copy the project

```bash
cd C:\Users\YourName\
# copy the goldbot/ folder here
cd goldbot
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

On Windows this installs `MetaTrader5` automatically.
On macOS/Linux it skips MT5 (for dev/testing only).

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
MT5_LOGIN=12345678
MT5_PASSWORD=YourPassword
MT5_SERVER=Exness-MT5Real8
SYMBOL=XAUUSD
BASE_RISK_PCT=1.5
MAX_DD_PCT=5.0
MAGIC_NUMBER=20240101
TELEGRAM_TOKEN=123456:ABCdef...
TELEGRAM_CHAT_ID=987654321
```

> **Find your Telegram chat ID:** message [@userinfobot](https://t.me/userinfobot)

### 4. Run

```bash
python main.py
```

You should see in the terminal:
```
2024-01-15 11:00:01 [INFO] MT5 connected — account 12345678, balance 10000.00 USD
2024-01-15 11:00:01 [INFO] Active symbol: XAUUSD
2024-01-15 11:00:01 [INFO] Main loop starting…
```

And a Telegram message: `🤖 GoldBot Online — XAUUSD SMC + Regime Engine`

---

## Running Tests (macOS / Linux / Windows)

No MT5 terminal needed — the test suite stubs MT5 automatically.

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
```

Expected output: `52 passed`

---

## Project Structure

```
goldbot/
├── main.py                    ← Start here — orchestration loop
├── config.py                  ← All constants (loaded from .env)
├── .env.example               ← Copy to .env and fill in credentials
│
├── core/
│   ├── connection.py          ← MT5 connect / reconnect
│   ├── data.py                ← OHLCV fetching
│   ├── execution.py           ← Place / close / modify orders
│   └── account.py             ← Balance, equity, floating P&L
│
├── regime/
│   ├── trend.py               ← ADX: STRONG_TREND / RANGING etc.
│   ├── volatility.py          ← ATR: HIGH_VOL / LOW_VOL
│   ├── session.py             ← Asia / London / NY / Overlap (GST)
│   ├── macro.py               ← ForexFactory news blackout
│   └── detector.py            ← Combines all 4 → RegimeState
│
├── strategy/
│   ├── structure.py           ← BOS + CHoCH detection
│   ├── fvg.py                 ← Fair Value Gap
│   ├── orderblock.py          ← Order Block
│   ├── liquidity.py           ← Liquidity sweeps / equal H&L
│   ├── bias.py                ← Daily + 4H + 1H directional bias
│   ├── confluence.py          ← 0–100 confluence scorer
│   └── signal.py              ← Master signal generator
│
├── regime_strategies/
│   ├── trending.py            ← Logic for ADX trending market
│   ├── ranging.py             ← Mean-reversion logic for range
│   ├── high_volatility.py     ← ATR expansion entry rules
│   ├── low_volatility.py      ← Compression breakout rules
│   └── news_filter.py         ← Block trades around news
│
├── trade_management/
│   ├── entry_manager.py       ← Primary entry + scale-in
│   ├── exit_manager.py        ← TP1 50% close / TP2 full close
│   ├── breakeven.py           ← Move SL to entry at 1R profit
│   ├── trailing_stop.py       ← ATR trail activates at 1.5R
│   ├── reversal_detector.py   ← Exit early on CHoCH / engulfing
│   └── position_monitor.py    ← Master loop — runs every 30s
│
├── risk/
│   ├── sizing.py              ← Fixed-fractional lot calculator
│   ├── adaptive_sizing.py     ← Kelly-lite win/loss streak adjuster
│   └── drawdown.py            ← Daily DD tracker + kill switch
│
├── filters/
│   ├── killzone.py            ← London / NY / Overlap only
│   ├── spread.py              ← Block if spread > 50 pts
│   ├── weekend.py             ← Block Fri 23:00 → Sun 03:00 GST
│   └── trade_limit.py         ← Max positions + floating loss gate
│
├── alerts/
│   └── telegram.py            ← Send alerts + trade summaries
│
├── logger/
│   ├── runtime_log.py         ← File + console logging setup
│   └── trade_log.py           ← JSON trade journal
│
├── dashboard/
│   ├── report_generator.py    ← Generates HTML report
│   └── templates/report.html  ← Bootstrap 5 + Chart.js template
│
├── data/
│   └── news_cache.json        ← ForexFactory calendar cache
│
├── logs/
│   ├── goldbot_YYYY-MM-DD.log ← Daily runtime log
│   └── trades.json            ← All trade records
│
└── tests/
    ├── test_regime.py
    ├── test_strategy.py
    ├── test_trade_management.py
    └── test_risk.py
```

---

## How It Works

### Main Loop (every 30 seconds)

```
Every 30s (FAST LOOP):
  └─ Monitor all open positions
       ├─ Reversal detected? → emergency exit
       ├─ Profit ≥ 1R?       → move SL to breakeven
       ├─ Profit ≥ 1.5R?     → activate ATR trailing stop
       ├─ Price at TP1?       → close 50%, move to BE
       ├─ Price at TP2?       → close remaining 50%
       └─ Friday 23:00 GST?  → force-close all

Every 60s (SIGNAL LOOP — kill zone only):
  ├─ Weekend?          → skip
  ├─ Kill zone?        → skip if outside London/NY
  ├─ News blackout?    → skip + Telegram warning
  ├─ Spread > 50pts?   → skip
  ├─ DD ≥ 5%?          → kill switch active, skip
  ├─ Fetch D1+4H+1H+15M OHLCV
  ├─ Detect regime     → RegimeState (trend+vol+session+news)
  ├─ Generate signal   → BUY / SELL / NONE
  ├─ Score ≥ threshold → 60–80 depending on regime
  ├─ Calculate lot     → risk% × DD multiplier × regime multiplier
  └─ Place order       → log + Telegram alert

Midnight GST (DAILY RESET):
  ├─ Reset drawdown baseline
  ├─ Generate HTML daily report
  └─ Send Telegram daily summary
```

### Regime × Strategy Matrix

| Trend | Volatility | Session | Action |
|---|---|---|---|
| STRONG_TREND | HIGH_VOL | London/NY | Best conditions — lot ×1.25 |
| STRONG_TREND | NORMAL_VOL | London | Standard trend-follow |
| STRONG_DOWNTREND | any | any | SELL only, BUY signals ignored |
| WEAK_TREND | any | any | Confluence threshold raised to 70 |
| RANGING | HIGH_VOL | London | Mean-reversion, tight TP |
| RANGING | LOW_VOL | any | **No trades** |
| any | any | ASIA | **No trades** |
| any | any | News ±30/15min | **No trades** |

### Risk Rules

| Condition | Risk % |
|---|---|
| Base | 1.5% |
| 2+ consecutive wins | 2.0% (max) |
| 1 loss | back to 1.5% |
| 2 consecutive losses | 1.0% |
| 3 consecutive losses | 0.5% (min) + Telegram warning |
| DD ≥ 3% | lot size halved |
| DD ≥ 5% | kill switch — no new trades rest of day |

---

## Confluence Scoring (0–100)

| Check | Points |
|---|---|
| Daily bias aligned with 4H | +20 |
| 4H BOS confirmation | +15 |
| 1H BOS confirmation | +15 |
| 15M Fair Value Gap | +10 |
| 15M Order Block | +10 |
| Liquidity sweep | +10 |
| Session = London / Overlap | +10 |
| ADX trending | +5 |
| ATR normal or high | +5 |
| **Minimum to trade** | **60** (70 in weak trend) |

---

## Generating the HTML Dashboard

```bash
python -c "from dashboard.report_generator import generate_full_report; generate_full_report()"
```

Opens `dashboard/report_full.html` in your browser automatically, showing:
- Equity curve chart
- Win rate by session, regime, day of week
- P&L heatmap (hour × day)
- Full trade table with R-multiples

---

## Demo Account Checklist (before going live)

- [ ] Run on demo for **2 full weeks minimum**
- [ ] Confirm Telegram alerts fire for entry, TP1, TP2, SL
- [ ] Trigger 3% DD warning — verify lot size halves
- [ ] Trigger 5% kill switch — verify all positions close
- [ ] Check `logs/trades.json` has correct R-multiples
- [ ] Open HTML report — equity curve and heatmap render correctly
- [ ] Test Friday 23:00 GST — verify weekend filter blocks new entries
- [ ] Manually verify scale-in only fires when price is in OB/FVG zone
- [ ] Confirm news blackout fires 30min before NFP / FOMC
- [ ] Run `python -m pytest tests/ -v` — all 52 tests pass

---

## Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `MT5_LOGIN` | — | MT5 account number |
| `MT5_PASSWORD` | — | MT5 account password |
| `MT5_SERVER` | `Exness-MT5Real8` | Broker server name |
| `SYMBOL` | `XAUUSD` | Symbol (auto-falls back to XAUUSDm) |
| `BASE_RISK_PCT` | `1.5` | Base risk per trade (%) |
| `MAX_DD_PCT` | `5.0` | Daily drawdown kill switch (%) |
| `MAGIC_NUMBER` | `20240101` | MT5 magic number for order tracking |
| `TELEGRAM_TOKEN` | — | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | — | Your Telegram chat ID |

---

## Stopping the Bot

Press `Ctrl+C` in the terminal. The bot sends a Telegram message `🛑 GoldBot stopped by user` and shuts down cleanly. Open positions are **not** auto-closed on stop — only the kill switch closes them.
