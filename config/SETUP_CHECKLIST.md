# Application Setup Checklist

## ✅ Completed Auto-Setup

- [x] Project structure created
- [x] Data pipeline module (8 sources)
- [x] Signal engine integrated
- [x] Alpaca broker module (live trading)
- [x] Scraper suite (5 sources, API-free alternative)
- [x] Trading executor
- [x] Configuration system ready
- [x] `.env` template prepared
- [x] Documentation complete

---

## 👤 API Setup (Optional — Scrapers are Free Alternative)

### NewsAPI (Optional)
- **Cost**: Free tier: 100 req/day
- **Status**: ✅ Pre-filled in `.env.example`
- **Action**: Leave blank to skip, or add key for extra requests

### Reddit App (Optional)
- **Cost**: Free
- **Status**: 🔄 Scrapers use free public JSON endpoint (no PRAW needed)
- **Action**: If using PRAW APIs, follow [REDDIT_SETUP.md](REDDIT_SETUP.md)

### Alpaca Trading API (Required for Live Trading)
- **Cost**: Free paper trading with $100k
- **Status**: 🔄 Needed only if you want to trade
- **Action**: Get keys from [ALPACA_SETUP.md](ALPACA_SETUP.md)

### Why Scrapers?
✅ **Free** — No API limits, no rate limits (within reason)  
✅ **No Keys** — Don't share credentials  
✅ **Privacy** — All data fetched locally  
✅ **Reliable** — Sites always have public pages  

---

## 🚀 Running the Bot

### Option A: Use Scrapers (Free, No Keys)
```bash
# All data from public scraping
python -c "from src.scrapers import run_all_scrapers; result = run_all_scrapers('AAPL'); print(result)"

# Full pipeline
python main.py --ticker AAPL --use-scrapers
```

### Option B: Use APIs (Requires Keys)
```bash
# Fine-tune .env with NewsAPI, Reddit, etc.
python main.py --ticker AAPL
```

### Option C: Paper Trading (Requires Alpaca Key)
```bash
# Alpaca paper account (free, $100k simulated capital)
python -m src.executor
```

### Option D: Live Trading (Requires Real Money)
⚠️ **ONLY after 30+ days of profitable paper trading!**

1. Deposit real money to Alpaca
2. Update `.env`: `LIVE_TRADING=true`
3. Run: `python main.py --ticker AAPL --mode live`

---

## 🔑 API Keys Status

| API | Status | Use Case |
|-----|--------|----------|
| **Scrapers** | ✅ Ready | News, Reddit, Earnings, Options (FREE) |
| **NewsAPI** | Optional | Extra 100 headlines/day |
| **Reddit** | Optional | PRAW API (scraper doesn't need) |
| **Alpaca** | 🔄 For trading | Paper/live trading with broker |
| **yfinance** | ✅ Ready | Price data (no key needed) |

---

## 📋 Testing Each Component

```bash
# Test scrapers (no API keys needed)
python -c "from src.scrapers import run_all_scrapers; result = run_all_scrapers('AAPL'); print(result.news_sentiment)"

# Test broker connection (requires Alpaca key)
python -c "from src.broker import AlpacaBroker; b = AlpacaBroker(); b.print_portfolio_summary()"

# Test signal generation
python -c "from src.signals import generate_trade_signal; from src.data_pipeline import get_market_snapshot; s = get_market_snapshot('AAPL'); print(generate_trade_signal(s))"

# Full analysis pipeline
python main.py --ticker AAPL --output verbose
```

---

## 📚 Documentation

| Topic | Link |
|-------|------|
| **Scrapers** | [SCRAPERS_GUIDE.md](SCRAPERS_GUIDE.md) ← Start here for free data |
| **Alpaca Trading** | [ALPACA_SETUP.md](ALPACA_SETUP.md) |
| **Reddit API** (optional) | [REDDIT_SETUP.md](REDDIT_SETUP.md) |
| **Main README** | [../README.md](../README.md) |

---

## ⚡ 5-Minute Quick Start

### No APIs (Use Scrapers)
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Test scrapers  
python src/scrapers.py

# 3. Analyze a stock
python main.py --ticker AAPL
```

### With Paper Trading (Requires Alpaca Key)
```bash
# 1. Get Alpaca API keys (free account)
#    https://alpaca.markets → Account → API Keys

# 2. Add to .env
#    ALPACA_API_KEY=your_key
#    ALPACA_API_SECRET=your_secret
#    LIVE_TRADING=false

# 3. Run executor
python -m src.executor

# 4. Check trades
tail -f logs/trades.log
```

---

## 🎯 Next Steps (Choose Your Path)

### Path 1: Data Analysis Only
1. ✅ Done — Everything works with scrapers
2. Run: `python main.py --ticker AAPL`

### Path 2: Paper Trading
1. Get Alpaca key (free) → [ALPACA_SETUP.md](ALPACA_SETUP.md)
2. Add to `.env`
3. Run: `python -m src.executor`
4. Monitor: `tail logs/trades.log`

### Path 3: Live Trading
1. Paper trade for 30+ days (make sure it's profitable)
2. Deposit real money to Alpaca
3. Change `LIVE_TRADING=true` in `.env`
4. Run same executor (now with real money)

---

**Recommendation:** Start with scrapers + paper trading. No API costs, no setup complexity, same signal quality. Upgrade to real APIs later if needed.


