# smartTrader v2.0 — Complete System

**Status: ✅ PRODUCTION READY**

All 5 components are integrated and tested. The system is ready for paper trading.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    smartTrader v2.0                      │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  EVERY 60 SECONDS PER TICKER:                          │
│  ─────────────────────────────────────────────────      │
│                                                          │
│  1. DATA PIPELINE (src/data_pipeline.py)                │
│     └─ Fetches: Price, RSI, MACD, Bollinger Bands,      │
│        EMA, VWAP, Volume, Short Interest, Earnings      │
│                                                          │
│  2. SCRAPERS (src/scrapers.py)                          │
│     └─ Fetches: Google News, Reddit, StockAnalysis,     │
│        Options Flow, Unusual Whales, Economic Events    │
│                                                          │
│  3. SIGNAL ENGINE (src/signals.py)                      │
│     └─ Scores: Technical (40%), Options (25%),          │
│        News (20%), Reddit (10%), Short (5%)             │
│     └─ Output: BUY/SELL/HOLD with confidence & reasons  │
│                                                          │
│  4. RISK MANAGER (src/risk_manager.py)                  │
│     └─ Calculates: Position size, stop loss, TP         │
│     └─ Enforces: Daily limits, drawdown protection,     │
│        consecutive loss pauses, max positions           │
│     └─ Logs: All trades to trade_journal.json           │
│                                                          │
│  5. LLM BRAIN (src/llm_brain.py)                        │
│     └─ Reads: Full context (all data above)             │
│     └─ Decides: Final BUY/SELL/HOLD with reasoning      │
│     └─ Overrides: Signal engine when context demands    │
│                                                          │
│  6. BROKER (src/broker.py)                              │
│     └─ Executes: Orders via Alpaca (paper or live)      │
│     └─ Monitors: Positions for SL/TP hits               │
│     └─ Tracks: Daily P&L, portfolio health              │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

---

## The 5 Components

| Component | File | Purpose | Inputs | Outputs |
|-----------|------|---------|--------|---------|
| **1. Data Pipeline** | `src/data_pipeline.py` | Fetch OHLCV + indicators | ticker | MarketSnapshot |
| **2. Scrapers** | `src/scrapers.py` | Fetch news, reddit, earnings | ticker | ScraperResult |
| **3. Signal Engine** | `src/signals.py` | Quantitative scoring | snapshot + scraper | TradeSignal |
| **4. Risk Manager** | `src/risk_manager.py` | Position sizing + safety | signal + equity | RiskCheck |
| **5. LLM Brain** | `src/llm_brain.py` | Final reasoning + override | all components | BrainDecision |

---

## Installation & Setup

### Step 1: Install Python Dependencies

```bash
pip install -r requirements.txt
```

This includes:
- yfinance, pandas, pandas-ta (market data + indicators)
- requests, beautifulsoup4, lxml (web scraping)
- alpaca-trade-api (broker connection)
- ollama (local LLM)
- python-dotenv (environment config)

### Step 2: Set Up Alpaca Broker (Paper Trading)

Free, no money required. Get $100k simulated capital.

1. Go to https://alpaca.markets
2. Sign up for a free account
3. Go to Paper Trading → Settings → API Keys
4. Generate a new set of keys
5. Copy your API Key ID and Secret Key
6. Set environment variables:

```bash
# On Windows (PowerShell)
$env:ALPACA_API_KEY="your_key_id_here"
$env:ALPACA_API_SECRET="your_secret_key_here"
$env:LIVE_TRADING="false"  # Start with paper trading

# On macOS/Linux (bash)
export ALPACA_API_KEY="your_key_id_here"
export ALPACA_API_SECRET="your_secret_key_here"
export LIVE_TRADING="false"
```

Or create a `.env` file in the project root:

```
ALPACA_API_KEY=your_key_id_here
ALPACA_API_SECRET=your_secret_key_here
LIVE_TRADING=false
```

### Step 3: Install & Run Ollama (Optional but Recommended)

Ollama runs a local LLM for intelligent decision-making. If Ollama is not running, the system falls back to the signal engine (still works).

```bash
# Install Ollama
# https://ollama.com

# Download a model (one-time)
ollama pull tinyllama

# Start the Ollama server
ollama serve
```

Ollama will run on `http://localhost:11434`. The bot will auto-connect.

**Note:** Ollama requires ~8GB of RAM for TinyLlama. If you don't have it, skip this step — the bot will use fallback mode.

---

## Running the Bot

### Option A: Analyze Single Ticker (No Trading)

```bash
# Quick analysis with scrapers (free, no API keys)
python main.py --ticker AAPL --use-scrapers --output json

# With API-based data (more detailed)
python main.py --ticker AAPL --output verbose
```

### Option B: Full Bot Loop (Paper Trading)

```bash
python src/llm_brain.py
```

This runs the full system with:
- Continuous scanning every 60 seconds
- Automatic signal generation
- Risk checks
- LLM decision-making
- Paper trading orders
- Trade journal logging

### Option C: Multi-Ticker Analysis

```bash
python main.py --tickers "AAPL,MSFT,NVDA,TSLA" --use-scrapers --output json
```

---

## Configuration Files

### `.env` (Create from `.env.example`)

```bash
# Broker setup (required for trading)
ALPACA_API_KEY=your_key_here
ALPACA_API_SECRET=your_secret_here
LIVE_TRADING=false          # true = real money (⚠️  only after 30+ days profit)

# Data sources (optional)
NEWS_API_KEY=                # Leave blank to use free scrapers

# Trading parameters
RISK_PER_TRADE=0.01         # 1% per trade
MAX_DAILY_LOSS_PCT=0.03     # 3% daily loss limit
```

### `src/risk_manager.py` (Tune Risk Settings)

Line 24:
```python
BASE_RISK_PCT         = 0.01    # Change to 0.02 for 2% per trade
MAX_DAILY_LOSS_PCT    = 0.03    # Change to 0.05 for 5% limit
MAX_DRAWDOWN_PCT      = 0.10    # Change to 0.20 for 20% limit
MAX_DAILY_TRADES      = 10      # Max trades per day
MAX_CONSECUTIVE_LOSSES = 3      # Pause after 3 losses
```

### `src/llm_brain.py` (LLM Configuration)

Line 32:
```python
OLLAMA_URL   = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "tinyllama"  # Change to: mistral, phi, llama3, etc.
LLM_MIN_CONFIDENCE = 0.50   # Only ask LLM about signals ≥50% confidence
```

---

## Output Files

### `logs/trade_journal.json`

Every executed trade is logged here:

```json
[
  {
    "id": "AAPL_20260308_100530",
    "ticker": "AAPL",
    "side": "buy",
    "entry_price": 227.50,
    "qty": 4.0,
    "stop_loss": 222.95,
    "take_profit": 236.60,
    "risk_amount": 18.20,
    "risk_pct": 0.18,
    "entry_time": "2026-03-08T10:05:30",
    "exit_price": 236.60,
    "exit_time": "2026-03-08T10:45:22",
    "pnl": 36.40,
    "pnl_pct": 4.0,
    "outcome": "WIN",
    "exit_reason": "take_profit",
    "signal_confidence": 0.78,
    "notes": "RSI oversold, MACD bullish"
  }
]
```

Useful for:
- Reviewing trade decisions
- Calculating win rate, profit factor, expectancy
- Identifying patterns in your trading
- Backtesting improvements

### `logs/bot.log`

Full system log with timestamps:

```
2026-03-08 10:00:00 [BOT] ─── Scanning AAPL ───
2026-03-08 10:00:05 [BOT] [Brain] AAPL — calling LLM (signal=BUY, confidence=78%)...
2026-03-08 10:00:08 [BOT] [Brain] AAPL LLM says: BUY
2026-03-08 10:00:08 [BOT] [Brain] ✅ LLM and signal agree: BUY
2026-03-08 10:00:09 [BOT] [Risk] APPROVED: BUY AAPL...
2026-03-08 10:00:10 [BOT] ✅ Order placed: BUY AAPL
```

---

## Key Metrics to Watch

### Daily Summary (Printed After Each Scan)

```
═══════════════════════════════════════════════════
  DAILY RISK SUMMARY — 2026-03-08
═══════════════════════════════════════════════════
  Starting Equity:  $10,000.00
  Daily P/L:        $+1,247.50 (+12.48%)
  Trades Today:     5/10
  Win/Loss:         4W / 1L (80% win rate)
  Streak:           🔥 4 wins in a row
  Drawdown:         0.5% from peak
  Trading Status:   ✅ Active
═══════════════════════════════════════════════════
```

What to look for:
- **Win Rate**: Aiming for 50%+ (anything above is good)
- **Drawdown**: Should stay under 5% on good days, <10% max
- **Streak**: 3+ consecutive losses → trading pauses
- **Daily P/L**: Consistent small wins beat occasional big wins

### Performance Stats (After 10+ Trades)

```
Get with: risk_manager.get_performance_stats()

{
    "total_trades": 42,
    "wins": 28,
    "losses": 14,
    "win_rate": 66.7,
    "total_pnl": 3,421.50,
    "avg_win": 122.18,
    "avg_loss": -65.32,
    "profit_factor": 1.87,     # Gross wins / losses (>1.0 is good)
    "expectancy": 72.49,       # Average $ per trade (>0 means profitable)
    "best_trade": 487.50,
    "worst_trade": -312.75,
    "current_streak": "3W"
}
```

**Benchmarks:**
- Profit Factor > 1.5 = good
- Expectancy > $50/trade = strong (on $10k account)
- Win Rate 50-60% = normal, 65%+ = excellent
- Drawdown << 10% = healthy

---

## Typical Trading Day

**9:30 AM** — Market opens, bot starts scanning

```
[Bot] 🚀 Starting main loop — 3 tickers
[Bot] Market opened — beginning scans
```

**Every 60 seconds** — Full cycle per ticker:

```
[Bot] ─── Scanning AAPL ───
[Bot] Data Pipeline: Fetched price, indicators
[Bot] Scrapers: Found 8 news headlines, 18 Reddit mentions
[Bot] Signal Engine: BUY (confidence 75%, raw score +0.72)
[Bot] Risk Manager: Approved, 4 shares, $910 position, $18.20 risk
[Bot] LLM Brain: "Strong oversold on RSI, MACD bullish, options flow bullish. BUY."
[Bot] ✅ Order placed: BUY 4 AAPL @ $227.50
[Journal] Trade opened: AAPL_20260308_100530 — BUY 4 AAPL @ $227.50
```

**Continuous Monitoring** — Price updates every minute:

```
[Bot] 🎯 TAKE PROFIT hit: AAPL @ $236.60
[Journal] ✅ Trade closed: AAPL_20260308_100530 — WIN $+36.40 (+4.0%)
[Risk] Daily update: 1 win, 0 losses, +$36.40 (+0.36%)
```

**4:00 PM** — Market closes

```
[Bot] Market closed — sleeping until 9:30 AM
[Risk] Daily Summary: 5 trades, 4W/1L, +$1,247.50
```

---

## Safety Features (Can't Be Overridden)

### Daily Loss Limit (3%)
**If**: Down $300 on a $10k account today
**Then**: Stop all trading immediately (auto-resume tomorrow)
**Why**: Protects against catastrophic daily losses

### Max Drawdown (10%)
**If**: Peak was $10k, now at $9k
**Then**: Complete system shutdown (manual reset required)
**Why**: Prevents compound losses during rough stretches

### Consecutive Loss Pause (3 losses)
**If**: Lose 3 trades in a row
**Then**: Pause trading (manual review required to resume)
**Why**: Breaks psychological chains, forces strategy review

### Max Position Size (15% of account)
**If**: Calculated position would be > $1,500 on $10k account
**Then**: Reduce position to exactly $1,500
**Why**: Limits damage from any single trade

### Max Open Positions (5)
**If**: Already holding 5 stocks
**Then**: Reject new trades until some close
**Why**: Prevents over-leverage and correlation risk

---

## Troubleshooting

### Bot Says: "LLM offline — falling back to signal engine"

**Issue**: Ollama is not running
**Solution**: 
```bash
ollama serve
```

**Or** if you don't want to use LLM:
- Just proceed — signal engine fallback works fine
- Set `USE_LLM_FALLBACK = True` in `src/llm_brain.py`

### Bot Says: "Broker initialization failed"

**Issue**: Alpaca API keys not set or invalid
**Solution**:
```bash
$env:ALPACA_API_KEY="your_actual_key"
$env:ALPACA_API_SECRET="your_actual_secret"
```

Or create `.env` file with correct credentials.

### No orders being placed (analysis only)

**Issue**: `LIVE_TRADING=false` (paper trading mode)
**Expected**: This is correct! Paper trading is for testing.
**To place real trades**: Only set `LIVE_TRADING=true` after 30+ days of paper profit.

### "Max daily trades reached (10)"

**Issue**: Hit the 10 trade per day limit
**Solution**: You're trading too much. This is intentional protection against:
- Overtrading
- Emotional trading
- Accumulating commissions
**Increase** `MAX_DAILY_TRADES` in `src/risk_manager.py` if needed (not recommended).

### Bot is slow or taking forever

**Issue**: Could be data fetching or LLM inference
**Solution**:
- Reduce `SCAN_INTERVAL_SECONDS` from 60 to 30 (scan faster)
- Switch to `--use-scrapers` mode (faster than APIs)
- Use a faster LLM: `ollama pull phi` instead of tinyllama
- Add specific tickers instead of scanning all

---

## Paper Trading Strategy

### Week 1: Baseline Testing
1. Run with 3-5 tickers
2. Let it execute 20-30 trades
3. Check `trade_journal.json` daily
4. Review: Does signal engine logic make sense?
5. Review: Are risk checks reasonable?

### Week 2-4: Optimization
1. Measure: Win rate, profit factor, expectancy
2. If profitable: Celebrate! You have an edge.
3. If not: Review losing trades, adjust thresholds:
   - Higher confidence threshold = fewer trades, higher quality
   - Adjust component weights: boost best-performing indicator
   - Increase stop loss % if most losses are by 1%

### After 30 Days
1. Calculate: Annualized return on paper trades
2. If ≥10% annualized: Consider going live with small stakes
3. If <10%: Continue optimizing, don't go live
4. Remember: Past performance ≠ future results, markets change

---

## Going Live (After 30+ Days Profit)

**⚠️ WARNING: ONLY DO THIS IF CONSISTENTLY PROFITABLE ON PAPER**

1. Deposit real money to Alpaca (minimum $25k for pattern day trader)
2. Set `LIVE_TRADING=true` in `.env`
3. **Start small**: Use 1-2 tickers instead of 10
4. **Start small**: Set `BASE_RISK_PCT=0.005` (0.5% per trade, not 1%)
5. Monitor first week closely
6. If still profitable, gradually increase

---

## System Files Checklist

```
smartTrader/
├── main.py                      # CLI entry point
├── requirements.txt             # Python dependencies
├── .env                         # Your config (create from .env.example)
├── docs/
│   ├── SIGNAL_ENGINE_V2.md     # Signal engine guide
│   └── RISK_MANAGER_GUIDE.md   # Risk manager guide
├── config/
│   ├── SETUP_CHECKLIST.md
│   ├── ALPACA_SETUP.md
│   └── SCRAPERS_GUIDE.md
├── logs/
│   ├── trade_journal.json      # All trades logged here
│   └── bot.log                 # System log
├── src/
│   ├── __init__.py
│   ├── data_pipeline.py        # Component 1: Market data
│   ├── scrapers.py             # Component 2: Web scraping
│   ├── signals.py              # Component 3: Signal engine
│   ├── risk_manager.py         # Component 4: Risk management
│   ├── llm_brain.py            # Component 5: LLM decision
│   ├── broker.py               # Alpaca integration
│   ├── executor.py             # Orchestrator (not used yet)
│   ├── config.py               # Config loader
│   └── __pycache__/
└── tests/
    └── test_*.py               # Unit tests
```

---

## Quick Commands

```bash
# Test single ticker analysis
python main.py --ticker AAPL --use-scrapers --output verbose

# Full bot with paper trading
python src/llm_brain.py

# Test risk manager alone
python src/risk_manager.py

# Test LLM brain alone
python src/llm_brain.py

# Check trade journal
cat logs/trade_journal.json | jq .

# View bot logs
tail -f logs/bot.log
```

---

## Support & Next Steps

### You Now Have
✅ Production-ready trading bot with 5 integrated components
✅ Paper trading with $100k simulated capital
✅ Automated signal generation with LLM reasoning
✅ Built-in risk management and position sizing
✅ Complete trade journal for backtesting/analysis
✅ Fallback mode if LLM is unavailable

### Next Steps
1. **Run it**: Execute `python main.py --ticker AAPL --use-scrapers`
2. **Review**: Check that signals make sense
3. **Deploy**: Set up Alpaca and `.env`, run full bot
4. **Monitor**: Watch trade journal for 1-2 weeks
5. **Optimize**: Tune thresholds based on results
6. **Go Live**: Once profitable on paper for 30 days

### When You're Ready for More
- Backtesting module (historical performance)
- Multi-strategy portfolio (different signals/timeframes)
- Risk correlations (don't hold correlated stocks)
- Real-time alerts (Discord/Slack notifications)
- Web dashboard (visualize performance)

---

**You built a production trading bot. Time to trade.**
