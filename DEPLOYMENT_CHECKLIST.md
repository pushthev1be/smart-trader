# Deployment Checklist — smartTrader v2.0

Use this checklist to verify the system is ready for paper trading.

---

## 📋 Deployment Method

Choose your deployment target:

- **Windows/Mac (Running on your PC)** → Follow this checklist
- **Debian/Ubuntu Server (Laptop/VPS)** → Use [DEBIAN_DEPLOYMENT.md](DEBIAN_DEPLOYMENT.md) instead (fully automated setup)

---

## Pre-Flight Checklist

### ✅ Environment Setup

- [ ] Python 3.8+ installed (`python --version`)
- [ ] Virtual environment created and activated
- [ ] All dependencies installed:
  ```bash
  pip install -r requirements.txt
  ```
- [ ] `.env` file created with Alpaca keys:
  ```bash
  ALPACA_API_KEY=your_key_here
  ALPACA_API_SECRET=your_secret_here
  LIVE_TRADING=false
  ```

### ✅ Component Verification

**Data Pipeline** (`src/data_pipeline.py`)
- [ ] Test: `python -c "from src.data_pipeline import get_market_snapshot; print('✓')"`

**Scrapers** (`src/scrapers.py`)
- [ ] Test: `python -c "from src.scrapers import run_all_scrapers; print('✓')"`

**Signals** (`src/signals.py`)
- [ ] Test: `python -c "from src.signals import generate_trade_signal; print('✓')"`

**Risk Manager** (`src/risk_manager.py`)
- [ ] Test: `python src/risk_manager.py`
- [ ] Expected: Demo trade showing position sizing working

**LLM Brain** (`src/llm_brain.py`)
- [ ] Test: `python src/llm_brain.py`
- [ ] Expected: Decision engine working (with or without Ollama)

**Broker Connection** (`src/broker.py`)
- [ ] Test: `python -c "from src.broker import AlpacaBroker; b = AlpacaBroker(); print(f'Equity: {b.get_portfolio().equity}')"`
- [ ] Expected: Shows your paper trading account equity

### ✅ Data Validation

**Market Data**
- [ ] Run: `python main.py --ticker AAPL --use-scrapers --output json`
- [ ] Verify output includes:
  - `ticker`, `price`, `timestamp`
  - `indicators`: RSI, MACD, Bollinger Bands, EMA, VWAP
  - `sentiment` with news/reddit scores
  - `options_flow` with put/call ratio

**Scraper Data**
- [ ] News headlines fetched (Google News)
- [ ] Reddit mentions fetched (4 subreddits)
- [ ] Sentiment scores calculated
- [ ] Options data retrieved

**Signal Generation**
- [ ] Output includes `action` (BUY/SELL/HOLD)
- [ ] Output includes `confidence` (0-1.0)
- [ ] Output includes `components` breakdown
- [ ] Output includes `reasoning` list

**Risk Check**
- [ ] Position size calculated
- [ ] Stop loss and take profit set
- [ ] Risk amount calculated
- [ ] Warnings displayed if applicable

---

## Paper Trading Setup

### ✅ Alpaca Configuration

- [ ] Account created at https://alpaca.markets
- [ ] Paper Trading mode enabled
- [ ] API keys generated
- [ ] Keys stored in `.env` file
- [ ] Test connection:
  ```bash
  python -c "from src.broker import AlpacaBroker; print(AlpacaBroker().is_market_open())"
  ```

### ✅ Log Directory

- [ ] `logs/` directory exists
- [ ] Can write to `logs/trade_journal.json`
- [ ] Can write to `logs/bot.log`
- [ ] Test:
  ```bash
  mkdir -p logs
  echo '[]' > logs/trade_journal.json
  ```

---

## Performance Baseline

Before running live, establish baselines with mock data:

### Run Demo Analysis

```bash
python main.py --ticker AAPL --use-scrapers --output verbose
```

Check output:
- [ ] Signal generated (BUY/SELL/HOLD)
- [ ] Confidence score provided
- [ ] Component breakdown shown
- [ ] Risk parameters calculated
- [ ] No errors in logs

### Run Risk Manager Demo

```bash
python src/risk_manager.py
```

Check output:
- [ ] Position sized correctly
- [ ] Stop loss and take profit set
- [ ] Risk parameters logged
- [ ] Trade journal entry created
- [ ] Daily summary displayed

### Run LLM Brain Demo

```bash
python src/llm_brain.py
```

Check output:
- [ ] Decision made (BUY/SELL/HOLD)
- [ ] Confidence calculated
- [ ] Reasoning provided
- [ ] Falls back to signal engine if Ollama unavailable

---

## Market Hours Test

**Test During Market Hours (9:30 AM - 4:00 PM ET)**

1. Run analysis on a live ticker:
   ```bash
   python main.py --ticker AAPL --use-scrapers --output json > test_output.json
   ```

2. Verify response includes current market data:
   - [ ] Price matches current live price (~5 min delay)
   - [ ] Volume is realistic for time of day
   - [ ] Indicators calculate correctly

3. Check that risk manager approves trades:
   ```bash
   python src/risk_manager.py
   ```
   - [ ] Approved or Rejected (both are okay for test)
   - [ ] Parameters calculated with no errors

---

## Configuration Review

Before deploying, verify all settings:

### Risk Settings (src/risk_manager.py:24)

- [ ] `BASE_RISK_PCT = 0.01` (1% per trade — conservative start)
- [ ] `MAX_DAILY_LOSS_PCT = 0.03` (3% daily loss limit)
- [ ] `MAX_DRAWDOWN_PCT = 0.10` (10% max drawdown)
- [ ] `MAX_DAILY_TRADES = 10` (prevents overtrading)
- [ ] `MAX_CONSECUTIVE_LOSSES = 3` (prevents hot streaks)

### Signal Settings (src/signals.py)

- [ ] Component weights sum to 1.0:
  ```
  Technical: 0.40 (40%)
  Options:   0.25 (25%)
  News:      0.20 (20%)
  Reddit:    0.10 (10%)
  Short:     0.05 (5%)
  ```
- [ ] Thresholds set:
  ```
  BUY threshold:  0.65 (≥65% confidence)
  SELL threshold: -0.65 (≤-65% confidence)
  HOLD: everything else
  ```

### LLM Settings (src/llm_brain.py:32)

- [ ] `OLLAMA_URL = "http://localhost:11434/api/generate"`
- [ ] `OLLAMA_MODEL = "tinyllama"` (or your preferred model)
- [ ] `USE_LLM_FALLBACK = True` (use signal engine if LLM down)
- [ ] `LLM_MIN_CONFIDENCE = 0.50` (only ask LLM about signals ≥50%)

---

## Files & Directories

```
smartTrader/
├── ✅ main.py
├── ✅ requirements.txt
├── ✅ .env                        (created with keys)
├── ✅ SYSTEM_GUIDE.md
├── ✅ SIGNAL_ENGINE_V2.md
├── ✅ RISK_MANAGER_GUIDE.md
├── ✅ DEPLOYMENT_CHECKLIST.md     (this file)
├── logs/                          (auto-created)
│   ├── trade_journal.json
│   └── bot.log
└── src/
    ├── ✅ __init__.py
    ├── ✅ data_pipeline.py
    ├── ✅ scrapers.py
    ├── ✅ signals.py
    ├── ✅ risk_manager.py
    ├── ✅ llm_brain.py
    ├── ✅ broker.py
    ├── ✅ executor.py
    ├── ✅ config.py
    └── __pycache__/
```

All core files present? 
- [ ] Yes, ready to deploy

---

## Starting the Bot

### One-Time Setup Commands

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Test each component
python main.py --ticker AAPL --use-scrapers --output json
python src/risk_manager.py
python src/llm_brain.py

# 3. Verify broker connection
python -c "from src.broker import AlpacaBroker; print(AlpacaBroker().get_portfolio().equity)"

# 4. Create log directory
mkdir -p logs
```

### Running the Bot

**Terminal 1: Start Ollama (optional but recommended)**
```bash
ollama serve
# Keep this running in background
```

**Terminal 2: Run the bot**
```bash
cd /path/to/smartTrader
python src/llm_brain.py
```

Expected output:
```
═══════════════════════════════════════
  LLM BRAIN TRADING BOT v2.0
═══════════════════════════════════════
[Bot] 🚀 Starting main loop — 3 tickers
[Bot] Scan interval: 60s
[Bot] Market opened — beginning scans

[Bot] ─── Scanning AAPL ───
[Bot] [Brain] AAPL — calling LLM (signal=BUY, confidence=75%)...
[Bot] ✅ Order placed: BUY AAPL
[Risk] Daily update: 1 trades, 0W/0L
```

---

## Monitoring During Trade Day

### Live Dashboard

Watch in real-time:
```bash
tail -f logs/bot.log
```

### Trade Journal

Check trades as they execute:
```bash
cat logs/trade_journal.json | jq -r '.[] | "\(.ticker) \(.side) @ \(.entry_price) — \(.outcome)"'
```

### Daily Performance

After market close, check:
```bash
python -c "from src.risk_manager import RiskManager; r = RiskManager(10000); print(r.get_performance_stats())"
```

---

## Troubleshooting

### "Broker initialization failed"

**Problem**: Alpaca API keys invalid or not set
**Solution**:
```bash
$env:ALPACA_API_KEY="actual_key_here"
$env:ALPACA_API_SECRET="actual_secret_here"
python -c "from src.broker import AlpacaBroker; AlpacaBroker()" 
```

### "LLM offline — using signal engine fallback"

**Problem**: Ollama not running
**Solution**: Either start Ollama:
```bash
ollama serve
```

Or proceed without it (fallback works fine).

### "No orders placed"

**Problem**: All signals rejected by risk manager
**Solutions**:
1. Check market hours (bot only trades 9:30 AM - 4:00 PM ET)
2. Check `logs/bot.log` for rejection reasons
3. Verify Alpaca can place orders:
   ```bash
   python -c "from src.broker import AlpacaBroker; b = AlpacaBroker(); b.buy('AAPL', reason='test')"
   ```

### "UnicodeEncodeError" in logs

**Problem**: Windows terminal encoding (cosmetic issue)
**Solution**: Not a real error, system is working. Use:
```bash
# Capture output to file instead
python src/llm_brain.py > trading_session.log 2>&1
```

---

## Deployment Steps (Summary)

```bash
# 1. Clone repo or navigate to smartTrader directory
cd smartTrader

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env with Alpaca keys
cp .env.example .env
# Edit .env with your actual keys

# 4. Test components
python main.py --ticker AAPL --use-scrapers --output json

# 5. Start Ollama (optional)
ollama serve &

# 6. Run the bot!
python src/llm_brain.py

# 7. Monitor in another terminal
tail -f logs/bot.log
```

---

## Success Criteria

After 1 week of paper trading:

✅ Bot is trading (≥3 trades per day)
✅ Win rate > 40% (breakeven is okay to start)
✅ No hard crashes or errors
✅ Trade journal populating steadily
✅ Risk manager limits working (daily stops, position caps)
✅ LLM providing reasoning for decisions (or fallback mode working)

If all above are met: **Ready for next phase!**

---

## After Paper Trading Success

Once profitable for 30+ days:

1. [ ] Fund Alpaca account ($25k minimum for day trading)
2. [ ] Set `LIVE_TRADING=true` in `.env`
3. [ ] Reduce risk: `BASE_RISK_PCT = 0.005` (0.5% per trade)
4. [ ] Start with 1-2 tickers instead of 10
5. [ ] Monitor closely first week
6. [ ] Increase scope only after consistent profit

---

**Ready to deploy? Checklist complete ✅**
