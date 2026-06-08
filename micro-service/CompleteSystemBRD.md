That's a lot to build — let me give you one master prompt that covers everything in the right order.Here is the single master prompt — split into 4 paste-able chunks so VS Code doesn't time out. Paste them in order, one session each.

---

## Chunk 1 of 4 — Backtesting + Walk-Forward + Monte Carlo

````
You are a senior quant engineer. Build these 3 modules completely for the goldbot project (Exness + MT5 + Python, XAUUSD). Zero placeholders.

═══════════════════════════════════════════════
MODULE 1 — backtesting/engine.py
═══════════════════════════════════════════════

Full vectorised backtester using historical OHLCV data.
Downloads real tick-quality M1 data from Dukascopy via the
`duka` library (pip install duka) for the date range specified.

Class BacktestEngine:
  __init__(symbol, start, end, spread_pts=30, commission_per_lot=3.5)
  load_data() → downloads or loads from cache (data/XAUUSD_M1.pkl)
  resample(df_m1, tf) → resamples M1 to any timeframe
  run(strategy_func, params: dict) → BacktestResult

BacktestResult dataclass:
  trades: List[TradeRecord]
  equity_curve: pd.Series
  total_return_pct: float
  annual_return_pct: float
  max_drawdown_pct: float
  win_rate: float
  profit_factor: float
  sharpe_ratio: float
  avg_r_multiple: float
  total_trades: int
  expectancy: float

TradeRecord dataclass:
  entry_time, exit_time, direction, entry, exit_price,
  sl, tp, result, pnl_usd, pnl_r, bars_held, session, regime

Slippage model:
  - Add 30pts spread to every entry (half on open, half on close)
  - Deduct commission_per_lot × lots from every trade P&L
  - Random slippage: ±0 to 5pts uniform on entry (realistic fill)

Write results to backtests/results_{timestamp}.json
Plot equity curve using matplotlib and save to backtests/equity_{timestamp}.png

═══════════════════════════════════════════════
MODULE 2 — backtesting/walk_forward.py
═══════════════════════════════════════════════

Walk-forward validation to prevent curve fitting.

Class WalkForwardValidator:
  __init__(engine: BacktestEngine, n_splits=5)
  
  run(strategy_func, param_grid: dict) → WalkForwardResult
    - Splits data chronologically into n_splits windows
    - Each window: 70% in-sample (train), 30% out-of-sample (test)
    - On in-sample: grid search param_grid using BacktestEngine
    - On out-of-sample: run best params, record performance
    - Never look ahead — strict chronological order

WalkForwardResult:
  splits: List[SplitResult]  # each with train/test metrics
  overall_oos_return: float  # combined out-of-sample return
  consistency_score: float   # % of OOS periods that were profitable
  degradation_ratio: float   # OOS return / IS return (>0.6 = good)
  recommended_params: dict   # params that generalised best
  verdict: "PASS" | "MARGINAL" | "FAIL"

Verdict rules:
  PASS: consistency > 60%, degradation > 0.6, OOS profitable
  MARGINAL: consistency 40–60% or degradation 0.4–0.6
  FAIL: consistency < 40% or OOS losing money

Print a clean summary table to console.
Save full results to backtests/walk_forward_{timestamp}.json

═══════════════════════════════════════════════
MODULE 3 — backtesting/monte_carlo.py
═══════════════════════════════════════════════

Monte Carlo simulation on completed backtest trade list.

Class MonteCarloSimulator:
  __init__(trades: List[TradeRecord], initial_balance=10000, n_sims=10000)

  run() → MonteCarloResult
    - Shuffle trade order randomly n_sims times
    - For each simulation compute: final equity, max_drawdown, ruin_point
    - Ruin = equity drops below 50% of starting balance

MonteCarloResult:
  initial_balance: float
  n_simulations: int
  percentile_5_return:  float   # worst 5% outcome
  percentile_25_return: float
  median_return:        float
  percentile_75_return: float
  percentile_95_return: float   # best 5% outcome
  max_dd_median:        float
  max_dd_worst_5pct:    float
  ruin_probability:     float   # % of sims that hit ruin
  min_recommended_capital: float  # capital where ruin_prob < 1%
  verdict: str  # human-readable interpretation

Plot:
  - Distribution of final equity (histogram with percentile markers)
  - Distribution of max drawdown
  - 20 sample equity curves overlaid (thin lines, semi-transparent)
  Save to backtests/monte_carlo_{timestamp}.png

═══════════════════════════════════════════════
MODULE 4 — backtesting/optimizer.py
═══════════════════════════════════════════════

Optuna-based parameter optimizer.
pip install optuna

Class StrategyOptimizer:
  __init__(engine: BacktestEngine, strategy_func, n_trials=200)

  optimize() → OptimizationResult
    Optuna study maximising Sharpe ratio (not raw return)
    Parameters to optimize:
      atr_sl_multiplier:     0.8 to 2.5  (step 0.1)
      atr_tp_multiplier:     1.0 to 4.0  (step 0.1)
      bos_lookback:          5 to 20     (int)
      adx_trend_threshold:   18 to 30    (int)
      min_confluence_score:  40 to 80    (int)
      atr_period:            10 to 21    (int)

  Pruning: prune trials with Sharpe < 0 after 50 trades
  Save study to backtests/optuna_study.db (SQLite, resumable)

OptimizationResult:
  best_params: dict
  best_sharpe: float
  best_return: float
  best_winrate: float
  n_trials_completed: int
  param_importance: dict  # which params matter most

Print top 10 trial results as table.
Save to backtests/optimization_{timestamp}.json

═══════════════════════════════════════════════
MODULE 5 — backtesting/run_full_analysis.py
═══════════════════════════════════════════════

Master script that runs the complete analysis pipeline:

1. Download/load XAUUSD M1 data 2020-01-01 to 2024-12-31
2. Run optimizer (200 trials) → get best_params
3. Run walk-forward validation with best_params
4. If walk-forward PASS or MARGINAL:
     Run full backtest with best_params
     Run Monte Carlo (10,000 sims)
     Print final summary report
5. If walk-forward FAIL:
     Print warning: strategy is curve-fitted, do not go live

Final console output:
═══════════════════════════════
GOLDBOT XAUUSD ANALYSIS REPORT
═══════════════════════════════
Backtest period:    2020-01-01 to 2024-12-31
Best params:        {atr_sl: 1.4, atr_tp: 2.8, ...}
Walk-forward:       PASS (68% consistency, 0.71 degradation)

BACKTEST PERFORMANCE
Total return:       +187.3%
Annual return:      +23.4%
Max drawdown:       -8.2%
Win rate:           54.1%
Profit factor:      1.87
Sharpe ratio:       1.43
Avg R-multiple:     0.82R
Total trades:       312

MONTE CARLO (10,000 sims, $10K start)
Median 1yr return:  +21.8%
Worst 5% scenario:  -4.2%
Ruin probability:   0.3%
Min capital:        $3,200

VERDICT: ✅ STRATEGY VALIDATED — safe to demo trade

Requirements: add to requirements.txt:
  duka>=0.5.0
  optuna>=3.5.0
  matplotlib>=3.8.0
  scipy>=1.11.0

All output files go to goldbot/backtests/ directory.
Create backtests/__init__.py and backtests/.gitkeep.
Generate all files completely. No placeholders.
````

---

## Chunk 2 of 4 — Macro Data Feeds (COT + DXY + Real Yields)

````
You are a senior quant engineer. Build these macro data modules for the goldbot project. Zero placeholders.

═══════════════════════════════════════════════
MODULE 1 — macro/cot_reader.py
═══════════════════════════════════════════════

Fetches CFTC Commitment of Traders (COT) report for Gold futures.
CFTC provides free CSV data at:
https://www.cftc.gov/files/dea/history/fut_disagg_txtonly_hist_2006_2016.zip
and current: https://www.cftc.gov/files/dea/history/fut_disagg_txtonly.zip

Class COTReader:
  __init__(cache_dir="data/cot")
  
  fetch_latest() → pd.DataFrame
    Downloads latest COT zip, extracts, filters for GOLD (COMEX)
    Caches to data/cot/gold_cot.csv
    Updates weekly (only re-downloads if cache > 7 days old)

  get_latest_reading() → COTReading dataclass:
    date: str
    commercial_net: int        # commercials net long/short contracts
    large_spec_net: int        # large speculators net position
    small_spec_net: int        # small speculators net position
    commercial_net_pct: float  # net as % of open interest (-100 to +100)
    large_spec_net_pct: float
    cot_signal: str            # "STRONG_BULL" | "BULL" | "NEUTRAL" | "BEAR" | "STRONG_BEAR"

  COT signal logic:
    Commercial traders are "smart money" — they hedge production.
    When commercials are extremely net long → contrarian BULL signal for gold.
    commercial_net_pct > +20% → STRONG_BULL
    commercial_net_pct > +10% → BULL
    commercial_net_pct -10% to +10% → NEUTRAL
    commercial_net_pct < -10% → BEAR
    commercial_net_pct < -20% → STRONG_BEAR

  get_cot_context_string() → str
    Returns formatted string for Claude AI context injection:
    "COT (as of 2024-01-12): Commercials net +18.3% of OI → BULL signal.
     Large specs net -12.1%. Smart money accumulating gold."

═══════════════════════════════════════════════
MODULE 2 — macro/dxy_monitor.py
═══════════════════════════════════════════════

Monitors US Dollar Index (DXY) in real time.
Uses yfinance to fetch DXY (ticker: "DX-Y.NYB")
pip install yfinance

Class DXYMonitor:
  __init__()

  get_dxy_data(period="5d", interval="1h") → pd.DataFrame
    Fetches DXY OHLCV data via yfinance
    Caches for 15 minutes to avoid rate limits

  get_dxy_reading() → DXYReading dataclass:
    current_price: float
    change_1d_pct: float
    change_1w_pct: float
    trend_1h: str        # "UPTREND" | "DOWNTREND" | "SIDEWAYS"
    trend_1d: str
    above_ma20: bool
    rsi_14: float
    dxy_signal: str      # impact on gold

  DXY to gold impact:
    DXY strong uptrend + rising → GOLD_BEARISH (reduce BUY lots by 30%)
    DXY weak/downtrend → GOLD_BULLISH (normal sizing)
    DXY sideways → NEUTRAL

  get_lot_adjustment_factor(signal_direction: str) → float:
    If signal_direction == "BUY" and dxy_signal == "GOLD_BEARISH": return 0.7
    If signal_direction == "SELL" and dxy_signal == "GOLD_BULLISH": return 0.7
    Else: return 1.0

  get_dxy_context_string() → str
    For Claude AI context injection.

═══════════════════════════════════════════════
MODULE 3 — macro/real_yields.py
═══════════════════════════════════════════════

Monitors US real yields (nominal yield minus inflation expectations).
Real yields are the single strongest structural driver of gold prices.
Falling real yields → gold bullish. Rising real yields → gold bearish.

Data sources (both free):
  US 10Y nominal yield: yfinance ticker "^TNX"
  5Y breakeven inflation (TIPS spread): FRED API
    FRED series: T5YIE (5-Year Breakeven Inflation Rate)
    FRED API key: free from fred.stlouisfed.org/docs/api/api_key.html

Class RealYieldsMonitor:
  __init__(fred_api_key: str)
    fred_api_key loaded from .env as FRED_API_KEY

  get_nominal_yield() → float
    US 10Y yield from yfinance, cached 15min

  get_breakeven_inflation() → float
    5Y breakeven from FRED API, cached 6 hours
    Endpoint: https://api.stlouisfed.org/fred/series/observations
    ?series_id=T5YIE&api_key={key}&limit=1&sort_order=desc&file_type=json

  get_real_yield() → float
    nominal_yield - breakeven_inflation

  get_real_yield_reading() → RealYieldReading dataclass:
    nominal_yield: float
    breakeven_inflation: float
    real_yield: float
    real_yield_7d_change: float
    trend: "RISING" | "FALLING" | "FLAT"
    gold_impact: "BULLISH" | "BEARISH" | "NEUTRAL"
    signal_strength: "STRONG" | "MODERATE" | "WEAK"

  Gold impact rules:
    real_yield < 0 → BULLISH (negative real yield = gold's sweet spot)
    real_yield falling by > 0.1% in 7 days → BULLISH
    real_yield rising by > 0.1% in 7 days → BEARISH
    else → NEUTRAL

  get_real_yield_context_string() → str

═══════════════════════════════════════════════
MODULE 4 — macro/macro_aggregator.py
═══════════════════════════════════════════════

Combines COT + DXY + Real Yields into a single macro score.

Class MacroAggregator:
  __init__(cot: COTReader, dxy: DXYMonitor, yields: RealYieldsMonitor)

  get_macro_score() → MacroScore dataclass:
    cot_signal: str
    dxy_signal: str
    real_yield_signal: str
    composite_score: int    # -3 to +3 (3 signals × -1/0/+1)
    overall_bias: str       # "STRONG_BULL" | "BULL" | "NEUTRAL" | "BEAR" | "STRONG_BEAR"
    lot_multiplier: float   # 0.5 to 1.25 based on alignment
    confidence: int         # 0-100

  Composite scoring:
    Each signal: BULLISH=+1, NEUTRAL=0, BEARISH=-1
    Sum = -3 to +3
    +3 → STRONG_BULL, lot_multiplier=1.25
    +2 → BULL, lot_multiplier=1.1
    +1 → slight bull, lot_multiplier=1.0
    0  → NEUTRAL, lot_multiplier=1.0
    -1 → slight bear, lot_multiplier=1.0
    -2 → BEAR, lot_multiplier=0.85
    -3 → STRONG_BEAR, lot_multiplier=0.7

  get_full_macro_context() → dict
    Returns all readings formatted for Claude AI context injection.
    Used in briefing_gate.py and pre_trade_gate.py.

.env additions:
  FRED_API_KEY=your_fred_api_key

requirements.txt additions:
  yfinance>=0.2.36
  fredapi>=0.5.0

Generate all files completely. No placeholders.
````

---

## Chunk 3 of 4 — Telegram Commands + Health Dashboard + Backup

````
You are a senior Python engineer. Build these 3 operational modules for the goldbot project. Zero placeholders.

═══════════════════════════════════════════════
MODULE 1 — alerts/telegram_commander.py
═══════════════════════════════════════════════

Two-way Telegram interface. Bot receives commands AND sends alerts.
Uses python-telegram-bot library (pip install python-telegram-bot==20.7)

Class TelegramCommander:
  __init__(token, chat_id, bot_controller)
    bot_controller: reference to main bot loop for live control

  start() → runs polling in background thread (non-blocking)
  stop()

Commands the bot responds to:
  /status    → sends full status message:
                "🤖 Bot Status
                 Running: ✅
                 Balance: $10,247.50
                 Equity: $10,312.80
                 Open positions: 1 (BUY 0.02 lots @ 2341.50)
                 Floating P&L: +$13.20 (+0.13%)
                 Today's trades: 3 | W:2 L:1
                 Daily P&L: +$47.30 (+0.46%)
                 Daily DD: 0.0% (limit: 5%)
                 Session: LONDON | Kill zone: ✅
                 Next news: NFP in 47 min ⚠️"

  /pause     → pauses new trade entries (existing trades managed)
               replies "⏸ Bot paused — managing open trades only"

  /resume    → resumes normal operation
               replies "▶️ Bot resumed"

  /close_all → closes all open positions immediately
               asks for confirmation: "⚠️ Close ALL positions? Reply /confirm_close"

  /confirm_close → executes close_all_positions()

  /risk 1.5  → sets risk % to given value (0.1 to 2.0 range)
               replies "✅ Risk set to 1.5% per trade"

  /sl_mult 1.4 → overrides ATR SL multiplier
               replies "✅ SL multiplier set to 1.4x ATR"

  /report    → generates and sends daily HTML report
               sends file attachment to Telegram

  /briefing  → triggers immediate Claude morning briefing
               sends full briefing text to Telegram

  /macro     → sends current COT + DXY + real yields reading

  /trades    → lists today's closed trades in a formatted table

  /help      → lists all available commands with descriptions

Security: only respond to messages from chat_id in .env
          log any unauthorised command attempt with sender info

═══════════════════════════════════════════════
MODULE 2 — dashboard/web_server.py
═══════════════════════════════════════════════

Lightweight Flask dashboard served on VPS port 5000.
Password protected (HTTP Basic Auth).
pip install flask flask-httpauth

Class BotDashboard:
  __init__(bot_state: dict, trades_csv: str, port=5000)
  start() → runs Flask in background thread

Routes:
  GET /          → main dashboard HTML (single page, auto-refreshes every 30s)
  GET /api/status → JSON snapshot of bot state
  GET /api/trades → JSON of all trades from trades.csv
  GET /health    → plain text "OK" (for VPS uptime monitoring)

Dashboard HTML (single self-contained file, no external dependencies except
CDN Chart.js via cdnjs.cloudflare.com):

Layout:
  Header: "GOLDBOT — XAUUSD" | status dot (green/red) | last updated time

  Row 1 — 4 metric cards:
    Balance | Today P&L | Win Rate (today) | Daily DD%

  Row 2 — 2 metric cards:
    Open Positions | Claude approvals today

  Row 3 — Equity curve chart (Chart.js line, last 30 days)

  Row 4 — Open positions table:
    Ticket | Direction | Lots | Entry | Current | P&L | SL | TP | Duration

  Row 5 — Today's closed trades table:
    Time | Direction | Lots | Entry | Exit | P&L | R | Result | Reason

  Row 6 — Bot log (last 20 lines from bot.log, monospace font)

Color scheme: dark theme, green for profits, red for losses.
Auto-refresh: <meta http-equiv="refresh" content="30">

.env additions:
  DASHBOARD_PASSWORD=your_password
  DASHBOARD_PORT=5000

═══════════════════════════════════════════════
MODULE 3 — utils/backup.py
═══════════════════════════════════════════════

Automated daily backup of all critical bot files.
Backs up to Google Drive using Google Drive API (free).
pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client

Class BotBackup:
  __init__(credentials_path="credentials.json", folder_name="GoldbotBackups")
    credentials.json: downloaded from Google Cloud Console
    (Service Account JSON key — no user OAuth needed)

  FILES_TO_BACKUP = [
    "trades.csv",
    "trade_memory.json",
    "post_trade_reviews.json",
    "bot.log",
    "briefing_*.json",
    "backtests/results_*.json",
  ]

  run_backup() → BackupResult:
    - Zips all files into goldbot_backup_{date}.zip
    - Uploads to Google Drive folder
    - Deletes local zip after upload
    - Deletes Drive backups older than 30 days
    - Returns BackupResult with success bool and file count

  schedule_daily(hour=2, minute=0):
    Uses APScheduler to run at 02:00 GST daily
    On success: log "✅ Backup complete"
    On failure: send Telegram alert "⚠️ Backup failed: {error}"

Also create utils/health_check.py:
  Sends a heartbeat ping to MT5 every 30 minutes.
  If MT5 connection lost: attempt reconnect 3 times with 30s delay.
  If all reconnects fail: send Telegram "🚨 MT5 CONNECTION LOST — manual intervention required"
  Track uptime: log every successful ping to uptime.log

Add backup + health check to main.py startup sequence.

Setup instructions to include:
  1. Create Google Cloud project
  2. Enable Drive API
  3. Create service account → download JSON key as credentials.json
  4. Share the GoldbotBackups folder with service account email
  5. Run: python -c "from utils.backup import BotBackup; BotBackup().run_backup()"

requirements.txt additions:
  flask>=3.0.0
  flask-httpauth>=4.8.0
  python-telegram-bot==20.7
  google-auth>=2.27.0
  google-api-python-client>=2.116.0

Generate all files completely. No placeholders.
````

---

## Chunk 4 of 4 — Prop Firm Mode + Multi-Symbol + Weekly Report + Full Test Suite

````
You are a senior quant engineer. Build these final modules for the goldbot project. Zero placeholders.

═══════════════════════════════════════════════
MODULE 1 — modes/prop_firm.py
═══════════════════════════════════════════════

Prop firm challenge mode configuration.
Targets: FTMO, MyForexFunds, The5%ers challenge rules.

Class PropFirmMode:
  __init__(firm: str, account_size: float, phase: int)
    firm: "FTMO" | "MFF" | "THE5ERS" | "CUSTOM"
    phase: 1 (challenge) | 2 (verification) | 3 (funded)

  FIRM_RULES = {
    "FTMO": {
      1: {"profit_target": 0.10, "max_daily_dd": 0.05,
          "max_total_dd": 0.10, "min_days": 10},
      2: {"profit_target": 0.05, "max_daily_dd": 0.05,
          "max_total_dd": 0.10, "min_days": 10},
      3: {"profit_target": None, "max_daily_dd": 0.05,
          "max_total_dd": 0.10, "min_days": None},
    },
    "MFF": { ... similar structure ... },
    "THE5ERS": { ... similar structure ... },
  }

  get_risk_config() → PropRiskConfig dataclass:
    max_risk_per_trade: float  # usually 0.5% in challenge
    max_daily_dd_pct: float
    max_total_dd_pct: float
    profit_target_pct: float
    max_trades_per_day: int    # conservative in challenge
    allowed_sessions: List[str]  # LONDON, NY only — no Asia
    trade_on_news: bool          # False during challenge

  get_challenge_status(balance, high_water_mark, profit_target) → dict:
    current_dd_pct: float
    profit_progress_pct: float   # % toward profit target
    days_remaining: int
    on_track: bool
    risk_warning: str | None

  get_challenge_dashboard_string() → str:
    "FTMO Phase 1 Challenge
     Target: +10% ($11,000) | Current: +3.2% ($10,320)
     Daily DD used: 1.2% / 5.0% limit
     Total DD used: 3.2% / 10.0% limit
     Days: 8 / 30 | Status: ON TRACK ✅"

.env additions:
  PROP_FIRM_MODE=false   # set to true to activate
  PROP_FIRM_NAME=FTMO
  PROP_FIRM_PHASE=1

═══════════════════════════════════════════════
MODULE 2 — utils/weekly_report.py
═══════════════════════════════════════════════

Auto-generates and emails a weekly PDF performance report.
Uses ReportLab for PDF generation.
pip install reportlab

Class WeeklyReportGenerator:
  __init__(trades_csv: str, email_to: str, email_from: str,
           smtp_host: str, smtp_port: int, smtp_pass: str)

  generate_weekly_report(week_ending: date) → bytes (PDF)

PDF contents (A4, dark header, clean tables):
  Page 1 — Summary:
    Title: "GOLDBOT Weekly Performance Report"
    Week: 2024-01-15 to 2024-01-19
    4 metric cards: Total P&L | Win Rate | Trades | Best Day
    Equity curve image (matplotlib, embedded)
    Key stats table:
      Profit Factor | Sharpe | Max DD | Avg R | Expectancy

  Page 2 — Trade Breakdown:
    By session (London vs NY): trades, win%, avg R
    By day of week: Mon–Fri table
    By trade type (scalp vs day): comparison
    Best 3 trades (green highlight)
    Worst 3 trades (red highlight)

  Page 3 — Full Trade Log:
    All trades in a table:
    Date | Dir | Entry | Exit | P&L | R | Session | Regime | Result
    Running equity column

  Page 4 — AI Insights:
    Claude's most common approval reasons this week
    Most common rejection reasons
    Most common post-trade patterns flagged
    Suggested improvement from post_trade_reviews.json

  send_email(pdf_bytes, week_ending):
    Sends PDF as attachment via SMTP
    Subject: "GoldBot Weekly Report — w/e 2024-01-19 | +$312 (+3.1%)"

  schedule_weekly(day="sunday", hour=23, minute=0):
    APScheduler: every Sunday at 23:00 GST

.env additions:
  REPORT_EMAIL_TO=your@email.com
  REPORT_EMAIL_FROM=bot@yourdomain.com
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_PASSWORD=your_app_password

═══════════════════════════════════════════════
MODULE 3 — utils/demo_live_switch.py
═══════════════════════════════════════════════

Safe demo ↔ live account switching with confirmation guard.

Class AccountSwitcher:
  __init__()
    Reads ACCOUNT_MODE from .env: "DEMO" | "LIVE"

  get_current_mode() → str
  
  switch_to_live():
    1. Print large warning banner:
       "⚠️⚠️⚠️ SWITCHING TO LIVE ACCOUNT ⚠️⚠️⚠️
        This will trade REAL MONEY on Exness.
        Current balance visible: [balance]
        Type 'CONFIRM LIVE TRADING' to proceed:"
    2. Require exact string input from terminal
    3. Require second confirmation: "Type account number last 4 digits:"
    4. Only then: update .env ACCOUNT_MODE=LIVE, reconnect MT5
    5. Send Telegram: "🔴 SWITCHED TO LIVE ACCOUNT"
    6. Log to switch_log.txt with timestamp

  switch_to_demo():
    Single confirmation, no double-check needed.
    Send Telegram: "🟢 SWITCHED TO DEMO ACCOUNT"

  is_live() → bool
  validate_mode() → called at bot startup, logs current mode clearly

.env additions:
  ACCOUNT_MODE=DEMO  # default always DEMO

═══════════════════════════════════════════════
MODULE 4 — tests/ (complete test suite)
═══════════════════════════════════════════════

Write full pytest test suite covering all critical logic.
Use pytest-mock for MT5 mocking. No real MT5 connection needed.

tests/test_backtest.py:
  - test_backtest_returns_result_with_all_fields()
  - test_slippage_reduces_profitability()
  - test_commission_deducted_per_trade()
  - test_equity_curve_length_matches_trades()

tests/test_walk_forward.py:
  - test_no_data_leakage_between_splits()
  - test_oos_metrics_computed_separately_from_is()
  - test_verdict_fail_when_oos_losing()

tests/test_monte_carlo.py:
  - test_ruin_probability_increases_with_large_losses()
  - test_percentile_5_below_median()
  - test_min_capital_covers_worst_case()

tests/test_regime.py:
  - test_adx_above_25_returns_strong_trend()
  - test_atr_expansion_returns_high_vol()
  - test_london_session_detected_at_1100_gst()
  - test_news_blackout_within_30min()

tests/test_risk.py:
  - test_lot_size_never_exceeds_2pct_risk()
  - test_kill_switch_triggers_at_exactly_5pct()
  - test_adaptive_sizer_increases_after_2_wins()
  - test_adaptive_sizer_drops_after_loss()

tests/test_execution.py (MT5 mocked):
  - test_buy_order_uses_ask_price()
  - test_sell_order_uses_bid_price()
  - test_spread_check_blocks_wide_spread()
  - test_magic_number_set_on_all_orders()

tests/test_strategy.py:
  - test_bos_bull_fires_above_swing_high()
  - test_fvg_detected_in_3_candle_gap()
  - test_confluence_score_sums_correctly()
  - test_signal_none_when_score_below_threshold()

tests/test_prop_firm.py:
  - test_ftmo_daily_dd_limit_5pct()
  - test_challenge_on_track_when_profit_positive()
  - test_risk_halved_in_prop_mode()

tests/conftest.py:
  - Fixtures: sample_df_15m, sample_df_1h, sample_df_daily
    (realistic XAUUSD OHLCV data, 200 rows each)
  - Fixture: mock_mt5 (mocks all mt5.* calls)
  - Fixture: sample_signal (realistic BUY signal dict)
  - Fixture: sample_regime (realistic RegimeState)

requirements.txt additions:
  pytest>=8.0.0
  pytest-mock>=3.12.0
  pytest-cov>=4.1.0
  reportlab>=4.1.0
  APScheduler>=3.10.0

Generate all files completely. No placeholders.
After all files, provide:
  - Complete updated requirements.txt (all modules combined)
  - Complete updated .env.example (all new keys added)
  - pytest command to run full suite with coverage:
    pytest tests/ -v --cov=. --cov-report=html
  - Production launch checklist (20 steps from zero to live)
````

---

Here's the overall architecture of what all 4 chunks build together:Here's exactly how to use these 4 chunks:

**Order matters.** Paste Chunk 1 first and fully generate before moving to Chunk 2. Each chunk builds independently so VS Code doesn't time out on one giant prompt.

**Chunk 1** is the most important — run it before writing a single live trade. The `run_full_analysis.py` script at the end will tell you definitively whether your strategy has edge or not. If it prints `FAIL`, fix the strategy before proceeding. This step alone separates professional algo traders from everyone else.

**Chunk 2** feeds macro intelligence into both the Claude gates and the regime engine. The DXY lot adjustment factor alone — reducing size by 30% when dollar is surging against gold — can materially improve risk-adjusted returns on a sub-$10K account.

**Chunk 3** is what makes the bot operationally safe when you're away from your desk in Dubai. Two-way Telegram means you can pause or close everything from your phone in seconds.

**Chunk 4** contains the prop firm mode which is worth building now even though you won't use it immediately. When you have 60 days of verified profitable demo trading, you flip `PROP_FIRM_MODE=true` and run an FTMO challenge — suddenly you're trading $100K instead of $10K with their money at risk.

The complete system after all 4 chunks: roughly 45 Python files, full test coverage, live macro feeds, AI decision gates, and a validated strategy — all for under $2/day in API costs at normal trading volume.


![alt text](image.png)