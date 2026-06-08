Critical gaps — will break the bot without these
Must build before first live trade

1
Proper backtesting on real tick data

MT5 strategy tester with real tick data (not just OHLCV). Without this you have no idea if the strategy actually works. Use MT5's built-in backtester or download Dukascopy tick data and test in Python.

critical
2–3 days
2
Walk-forward validation

Split data: train on 2020–2022, validate on 2023, test on 2024. If it only works on the training period it is curve-fitted and will fail live. This is the single most common reason bots fail.

critical
1–2 days
3
Slippage and commission modeling

Exness XAUUSD spread is ~20–35 pts live. Your backtest must include realistic spread + $3–5 commission per lot. Ignoring this can make a losing strategy look profitable on paper.

critical
2 hours
4
MT5 demo → live account switch logic

A single config flag that switches between demo and live. Hard to do safely after the fact. Build it now so you never accidentally trade live with test code.

critical
1 hour
5
Session token refresh for MT5

MT5 Python connection silently drops after ~8–12 hours. Without auto-reconnect the bot stops trading but you won't know. Add a heartbeat ping every 30 min and auto-reconnect on failure.

critical
2 hours
High impact — serious edge improvements
Build these in week 2–3

6
COT (Commitment of Traders) data feed

Weekly CFTC COT report shows net positioning of commercial hedgers vs speculators on gold. When commercials are extremely net-long, gold tends to rally. Free from CFTC API. Major institutional edge.

high
1 day
7
DXY correlation filter

Gold and DXY have ~-0.85 correlation. Fetch DXY price in real time. If DXY is in a strong uptrend, reduce lot size on BUY gold trades by 30%. Adds a live macro filter to every entry.

high
3 hours
8
Real yields monitor (US10Y - CPI)

Real yields are the strongest macro driver of gold. Falling real yields = gold bullish. Fetch US10Y yield from FRED API (free). Compare against last CPI print. Feeds directly into Claude briefing context.

high
4 hours
9
Parameter optimizer with Optuna

Instead of hardcoding ATR multiplier = 1.5, use Optuna to find the best values across your backtest period. Runs hundreds of backtests automatically. Prevents guesswork on key numbers.

high
1–2 days
10
Monte Carlo simulation

Take your backtest trade list and randomly shuffle the order 10,000 times. Shows the range of possible equity curves — worst-case drawdown, expected return distribution. Tells you if $10K is enough capital.

high
1 day
11
Telegram command interface

Send commands TO the bot via Telegram: /status, /pause, /resume, /close_all, /risk 0.5, /report. Right now it only sends alerts out. Two-way control from your phone is essential when traveling.

high
1 day
Medium impact — quality of life and reliability
Build these in month 2

12
Health monitoring dashboard (local web UI)

Simple Flask/FastAPI page on the VPS showing: bot status, current equity, today's trades, open positions, last signal, last Claude decision. Access from browser anywhere. No cloud needed.

medium
1–2 days
13
Automated VPS backup

Daily backup of trades.csv, trade_memory.json, post_trade_reviews.json, and .env to Google Drive or Dropbox. If the VPS crashes you lose nothing. Add to cron: 0 2 * * * python backup.py

medium
2 hours
14
Correlation guard — avoid correlated signals

If the bot somehow opens 2 trades in quick succession on the same bias, they are fully correlated — doubling real risk. Add a 4-hour cooldown after any trade closes before allowing a same-direction entry.

medium
1 hour
15
Weekly performance email report

Every Sunday midnight: auto-generate a weekly PDF summary (win rate, P&L, best/worst trade, equity curve image) and email it to yourself. Keeps you accountable and tracking progress without manual work.

medium
1 day
16
Minimum viable unit test suite

At minimum: test that BOS detection fires correctly, ATR math is right, lot sizing never exceeds 2% risk, and kill switch triggers at exactly 5% DD. Run pytest before every deployment. Prevents regression bugs.

medium
1 day
Scale-up layer — once profitable on demo for 60+ days
Do not build these until the core is proven

17
Multi-symbol expansion (EURUSD, BTCUSD, US30)

Once XAUUSD is stable, the same regime + SMC logic works on other instruments. Add symbol config and run parallel instances. Each adds a new income stream with no new strategy work.

scale
1 week
18
Prop firm challenge mode

FTMO, MyForexFunds, and similar firms give $100K–$200K funded accounts if you pass a 30-day challenge. Build a "challenge mode" config: max 5% DD, max 10% total DD, 10% profit target, conservative sizing. Pass the challenge → trade their money.

scale
2 days config
19
Fine-tuned Claude system prompts from trade history

After 200+ reviewed trades, your post_trade_reviews.json becomes training data. Use it to refine the system prompts — add patterns Claude missed, remove false signals it approved. The AI literally gets smarter from your trades.

scale
ongoing
20
Signal selling / copy trading

Once verified profitable for 6+ months on Myfxbook, you can sell signals on MQL5 marketplace or run a copy trading service. At $30–100/month per subscriber, 50 subscribers = $1,500–5,000/month passive on top of your own P&L.

scale
setup only
Honest build timeline for $10K starting capital
Weeks 1–3
Build core bot + backtest. No live trading yet.
Weeks 4–6
Demo account only. Fix bugs. Validate signals match backtest.
Weeks 7–10
Live with 0.01 lots ($10K). Confirm execution works.
Month 3–4
Scale to full 1% risk if demo + live both profitable.
Month 6+
Consider prop firm challenge with proven track record.
Realistic month 1 target
2–3% on $10K = $200–300. Not life-changing yet. That's fine.
Biggest risk right now
Going live before proper backtesting. Do not skip items 1–3.
Build backtesting module ↗ Build Telegram commands ↗