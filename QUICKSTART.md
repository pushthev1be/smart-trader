# Quick Start Guide - 3-5 Minutes to Your First Trade Signal

Choose your path below. **No API keys needed** if you use scrapers.

---

## 🚀 Path 1: Start Immediately (Free Scrapers Only) — 3 Minutes

**What you get:** Market analysis signals using 100% free data sources.  
**Keys needed:** None  
**Cost:** $0

### Step 1: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Run Your First Analysis
```bash
python main.py --ticker AAPL --use-scrapers
```

**Output shows:**
- News sentiment (Google News + Yahoo Finance)
- Reddit sentiment (r/wallstreetbets, r/stocks, r/investing, r/StockMarket)
- Earnings forecast (next date, days until, analyst targets)
- Options flow (put/call ratio, unusual activity)
- Final trade signal: **BUY / SELL / HOLD** with confidence score

### Step 3: Analyze Multiple Stocks
```bash
python main.py --tickers "AAPL,MSFT,NVDA,TSLA" --use-scrapers --output table
```

### That's It! 
You now have a fully functional trading signal engine with **zero API costs**.

---

## 📊 Path 2: Add Paper Trading (Safe, $100k Simulated) — 5 Minutes

This path adds **live paper trading** with Alpaca (risk-free testing).

**What you get:** Everything in Path 1 + simulated trading.  
**Keys needed:** Alpaca API key (free)  
**Cost:** $0  
**Time to Profit:** 30 days of paper trading

### Step 1: Create Alpaca Account
1. Go to https://alpaca.markets
2. Sign up (free account)
3. Wait for email confirmation
4. Log in to dashboard

### Step 2: Get Your API Keys
1. Click **Account** (top right)
2. Click **API Keys**
3. Click **Create New** (or use default key)
4. Copy two values:
   - **API Key ID** → ALPACA_API_KEY
   - **Secret Key** → ALPACA_API_SECRET

### Step 3: Add Keys to .env
```bash
# Copy template to .env
cp .env.example .env

# Edit .env file (Windows Notepad or VS Code):
ALPACA_API_KEY=PK1234567890ABCD      # Copy from step 2
ALPACA_API_SECRET=abc123def456...    # Copy from step 2
LIVE_TRADING=false                   # IMPORTANT: Keep false for paper trading
```

### Step 4: Run Paper Trading
```bash
# Single stock
python main.py --ticker AAPL

# Or with scraper data (recommended if no NewsAPI key)
python main.py --ticker AAPL --use-scrapers

# Multiple stocks
python main.py --tickers "AAPL,MSFT,NVDA" --use-scrapers
```

### Step 5: Monitor Your Paper Account
```bash
# Check portfolio
python -c "from src.broker import AlpacaBroker; b = AlpacaBroker(); b.print_portfolio_summary()"

# View recent trades
tail -f logs/trades.log
```

### Step 6: Trade for 30 Days
- Let the bot run and generate signals
- Monitor P/L in `logs/trades.log`
- Aim for consistency (profitability, not one-off wins)
- After 30+ days profitable → proceed to Step 7

### Step 7: Go Live (Real Money) ⚠️
**Only do this after 30+ days of profitable paper trading!**

1. Deposit real money to Alpaca account
2. Generate LIVE API keys (different from paper keys)
3. Update `.env`:
   ```
   ALPACA_API_KEY=your_live_key_here
   ALPACA_API_SECRET=your_live_secret_here
   LIVE_TRADING=true
   ```
4. Run: `python main.py --ticker AAPL`
5. ✅ Now trading with real money!

---

## ✅ Path 3: Benchmark Against Crypto (Just Curious?) — 5 Minutes

Want to test the strategy but prefer free financial data with no trading?

```bash
# Analyze multiple stocks without trading
python main.py --tickers "AAPL,MSFT,NVDA,TSLA,XOM" --use-scrapers --output table

# See detailed reasoning for each signal
python main.py --ticker AAPL --use-scrapers --output verbose
```

---

## 📊 Understanding the Output

### Table Output (`--output table`)
```
============================================================
  smartTrader v2.0 - Market Analysis Engine
  Mode: FREE SCRAPERS (no API keys needed)
============================================================

[AAPL] Fetching market snapshot...
────────────────────────────────────────────────────────────

Signal: BUY (Confidence: 75.2%)
Entry:     $225.34
Stop Loss: $220.83
Target:    $234.85
R/R Ratio: 2.00:1

Factors:
  • News sentiment positive (Google News coverage)
  • Reddit mentions up 45% (r/wallstreetbets bullish)
  • Options flow shows unusual call volume (3.2x baseline)
  • Earnings in 22 days (not imminent, OK to trade)
  • Analyst target: $245 (+8.7% upside)
```

### Understanding Signals
- **BUY** (Green ✅): Confidence > 60%, multiple bullish factors
- **SELL** (Red ⛔): Confidence > 60% bearish, oversold conditions
- **HOLD** (Yellow ⏸️): Mixed signals, < 60% confidence

---

## 🔧 Common Commands

```bash
# Help menu
python main.py --help

# Single stock, API-based data (if you have keys)
python main.py --ticker AAPL

# Single stock, scraper-based data (no keys, free)
python main.py --ticker AAPL --use-scrapers

# Multiple stocks, scraper-based
python main.py --tickers "AAPL,MSFT,NVDA" --use-scrapers

# Change output format
python main.py --ticker AAPL --output verbose  # Detailed JSON
python main.py --ticker AAPL --output table    # Human-readable

# Paper trade (requires Alpaca key in .env)
python -m src.executor

# Check portfolio
python -c "from src.broker import AlpacaBroker; b = AlpacaBroker(); b.print_portfolio_summary()"

# Test scrapers directly
python src/scrapers.py
```

---

## ❓ Troubleshooting

### "ModuleNotFoundError: No module named 'yfinance'"
**Fix:** Install dependencies
```bash
pip install -r requirements.txt
```

### "Error analyzing AAPL: APIError"
This usually means:
- No API key provided (use `--use-scrapers` flag)
- Or Alpaca key is invalid

**Fix:**
```bash
# Use free scrapers
python main.py --ticker AAPL --use-scrapers

# Or verify Alpaca key in .env
cat .env | grep ALPACA
```

### "ConnectionError: Max retries exceeded"
Scraper hit rate limit or network issue.

**Fix:** Auto-retries after 2-5 seconds. Just wait, it'll recover.

### "How do I check my paper trading P/L?"
```bash
tail -f logs/trades.log
```

Or check the Alpaca dashboard: https://app.alpaca.markets

---

## 📚 Next Steps

### Learn More
- [SCRAPERS_GUIDE.md](config/SCRAPERS_GUIDE.md) — How the free data sources work
- [ALPACA_SETUP.md](config/ALPACA_SETUP.md) — Detailed Alpaca integration guide
- [README.md](README.md) — Full project documentation
- [SETUP_CHECKLIST.md](config/SETUP_CHECKLIST.md) — Master setup reference

### Run Advanced Scenarios
1. **Backtesting** (coming soon)
2. **Discord alerts** when BUY signals trigger
3. **Slack integration** for position updates
4. **Custom indicators** (add your own TA)
5. **Multi-broker support** (IB, TD Ameritrade, etc.)

### Contribute
See [CONTRIBUTING.md](CONTRIBUTING.md) to add features!

---

## 💬 Support

- **Stuck?** Check [SETUP_CHECKLIST.md](config/SETUP_CHECKLIST.md)
- **Questions about scrapers?** See [SCRAPERS_GUIDE.md](config/SCRAPERS_GUIDE.md)
- **Alpaca issues?** See [ALPACA_SETUP.md](config/ALPACA_SETUP.md)
- **Code issues?** Check [README.md](README.md) documentation

---

## ⚠️ Risk Disclaimer

**Paper trading is FREE and SAFE.** Use it.

**Live trading with real money is RISKY.**
- Start small (1-2% of portfolio per trade)
- Only trade after 30+ days profitable on paper
- Never invest money you can't afford to lose
- Past performance ≠ future results

---

**Ready?** Pick your path above and start in 3-5 minutes! 🚀
