# smartTrader v2.0

**Intelligent Automated Trading System** — Complete market intelligence from 8 integrated data sources.

**Status:** ✅ Production Ready | **Paper Trading:** Ready to trade today | **Real Money:** Deploy after 30+ days profit validation

---

## 🚀 Quick Start (Choose Your Path)

### Windows/Mac (Your PC)
```bash
pip install -r requirements.txt
cp .env.example .env  # Add Alpaca keys
python src/llm_brain.py
```
See [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md)

### Debian/Ubuntu Laptop ⭐ (Easiest)
```bash
chmod +x setup.sh && ./setup.sh
nano ~/tradingbot/.env  # Add keys
./start.sh
```
See [DEBIAN_DEPLOYMENT.md](DEBIAN_DEPLOYMENT.md) — fully automated, includes auto-start on boot

---

## Features

### 📊 Data Sources
1. **Price/OHLCV Data** - Real-time candlesticks via yfinance
2. **Technical Indicators** - RSI, MACD, Bollinger Bands, EMAs, VWAP (pandas-ta)
3. **News Sentiment** - AI-scored headlines from NewsAPI
4. **Reddit Sentiment** - Community positioning from r/wallstreetbets, r/stocks, etc.
5. **Options Flow** - Smart money positioning via put/call ratios & unusual volume
6. **Earnings Calendar** - Auto-pause trading within 3 days of earnings
7. **Economic Calendar** - Automatic halt on high-impact Fed/economic events
8. **Short Interest** - Squeeze potential scoring

### 🤖 Signal Engine
- **Multi-factor fusion**: Technical + sentiment + options + fundamentals
- **Weighted decision logic**: Confidence-scored BUY/SELL/HOLD signals
- **Risk management**: Automatic ATR-based stop losses & position sizing
- **Safety overrides**: Earnings blackout + economic event pauses

### 💼 Live Trading (Alpaca)
- **Paper Trading**: $100k virtual capital, no fees, risk-free learning
- **Bracket Orders**: Auto stop loss + take profit on every trade
- **Position Management**: Track open trades, unrealized P/L, account health
- **Emergency Stops**: Immediate liquidation if daily loss limit hit
- **Market Hours Check**: Never trade when market is closed
- **Order Logging**: Complete audit trail of all trades

### 🛡️ Safety Mechanisms
- Earnings proximity detection (pauses trading within 3 days)
- High-impact economic calendar monitoring (auto-pauses on Fed announcements)
- Daily loss limit enforcement (stops all trading if down 3%)
- Max position sizing (never risk >10% of portfolio on one trade)
- Daily P/L tracking (know your daily performance instantly)

---

## 🚀 Quick Start (3-5 Minutes)

**Want to start RIGHT NOW with NO API keys?** ✅

Use the **free web scrapers** — no cost, no limits, no setup:
```bash
pip install -r requirements.txt
python main.py --ticker AAPL --use-scrapers
```

Done! You get market analysis with 100% free data sources.

**Want to add trading?** Get an Alpaca API key (5 min):
```bash
# Update .env with your Alpaca keys
python main.py --ticker AAPL  # Paper trading (risk-free)
```

### 📖 Full Setup Guide
See **[QUICKSTART.md](QUICKSTART.md)** for step-by-step instructions:
- Path 1: Immediate start with free scrapers (3 min)
- Path 2: Add paper trading with Alpaca (5 min)
- Path 3: Go live with real money (30+ days later)

### Basic Commands
```bash
# Analyze with free scrapers (no API keys needed)
python main.py --ticker AAPL --use-scrapers

# Analyze multiple stocks
python main.py --tickers "AAPL,MSFT,NVDA" --use-scrapers

# Change output format
python main.py --ticker AAPL --use-scrapers --output table
python main.py --ticker AAPL --use-scrapers --output verbose

# Paper trade with Alpaca (requires API key in .env)
python -m src.executor

# Check your portfolio
python -c "from src.broker import AlpacaBroker; AlpacaBroker().print_portfolio_summary()"
```

---

## Advanced: Data Sources

### Free Scrapers (Built-In, No Keys)
1. **Google News** - RSS feed headlines (no login)
2. **Yahoo Finance News** - Stock-specific news
3. **Reddit** - 4 major subreddits via public JSON API
4. **StockAnalysis** - Earnings, analyst targets, financials
5. **Unusual Whales** - Options flow (falls back to yfinance)

See [SCRAPERS_GUIDE.md](config/SCRAPERS_GUIDE.md) for details.

### Optional APIs (Paid/Rate-Limited)
- **NewsAPI** - Extra 100 headlines/day (free tier)
- **Reddit PRAW** - If you prefer the official API
- **yfinance** - Markets data (no key needed)
- **Alpaca** - Paper/live trading

---

## Project Structure

```
smartTrader/
├── src/
│   ├── __init__.py              # Package exports
│   ├── data_pipeline.py         # 8 data sources + MarketSnapshot
│   ├── signals.py               # Signal engine & TradeSignal generation
│   ├── broker.py                # Alpaca broker connection & orders
│   ├── executor.py              # Trading execution engine
│   └── config.py                # Configuration management
├── tests/                       # Unit tests
├── config/
│   ├── REDDIT_SETUP.md         # Reddit API setup guide
│   ├── ALPACA_SETUP.md         # Alpaca trading setup guide
│   └── SETUP_CHECKLIST.md      # Full setup checklist
├── logs/                        # Trade logs
├── main.py                      # CLI entry point
├── requirements.txt             # Python dependencies
├── .env.example                 # API keys template
├── .env                         # Your actual API keys (local only)
└── README.md                    # This file
```

---

## Core Classes

### `MarketSnapshot`
Unified market state object containing all 8 data sources:
```python
snapshot = get_market_snapshot("AAPL")

# Access data
print(snapshot.price)               # Current price
print(snapshot.rsi)                 # RSI indicator
print(snapshot.news_sentiment_score) # News sentiment
print(snapshot.options.put_call_ratio) # Options flow
print(snapshot.earnings.days_until_earnings) # Earnings date
```

### `TradeSignal`
Generated signal with entry/exit logic:
```python
signal = generate_trade_signal(snapshot)

print(signal.action)          # "BUY", "SELL", or "HOLD"
print(signal.confidence)      # 0.0 to 1.0
print(signal.entry_price)     # Recommended entry
print(signal.stop_loss)       # Risk limit
print(signal.take_profit)     # Profit target
print(signal.risk_reward_ratio) # R/R ratio
```

### `AlpacaBroker`
Direct broker connection for live trading:
```python
broker = AlpacaBroker()

# Get account status
portfolio = broker.get_portfolio()
print(f"Equity: ${portfolio.equity:,.2f}")
print(f"Daily P/L: ${portfolio.daily_pl:+,.2f}")

# Place a trade
order = broker.buy("AAPL", reason="Strong buy signal")
print(f"Order ID: {order.order_id} [{order.status}]")

# Monitor positions
for pos in portfolio.positions:
    print(f"{pos.ticker}: +{pos.unrealized_pl_pct:.1f}%")
```

### `TradingExecutor`
Full pipeline: data → signal → execution:
```python
executor = TradingExecutor(enable_live_trading=False)  # Paper trading

# Analyze and trade
result = executor.analyze_and_trade("AAPL", company_name="Apple")
print(f"Action: {result['signal'].action}")

# Monitor all positions
inventory = executor.monitor_positions()

# Emergency close all
executor.emergency_close_all("Manual stop")
```

---

## API Key Setup
**See [config/REDDIT_SETUP.md](config/REDDIT_SETUP.md) for detailed guide**

### Alpaca Trading API (Free paper trading)
1. Go to https://alpaca.markets
2. Sign up for free account ($100k paper trading capital)
3. Account → API Keys → Create New API Key
4. Copy `API KEY ID` and `SECRET KEY` to `.env`
5. Keep `LIVE_TRADING=false` for paper trading

**See [config/ALPACA_SETUP.md](config/ALPACA_SETUP.md) for detailed guide**


### NewsAPI (Free - 100 requests/day)
1. Go to https://newsapi.org/register
2. Sign up for free tier
3. Copy API key to `.env`

### Reddit API (Free)
1. Go to https://reddit.com/prefs/apps
2. Click "create an app" (script type)
3. Get `client_id` and `client_secret`
4. Copy to `.env` with your Reddit username

### Other Data Sources
✅ **No API keys needed** for:
- yfinance (price, options, earnings, short interest)
- ForexFactory (economic calendar via web scrape)

---

## Configuration

Edit `.env`:
```bash
# API Credentials
NEWS_API_KEY=your-key-here
REDDIT_CLIENT_ID=your-id-here
REDDIT_SECRET=your-secret-here
REDDIT_USER=your-username-here

# Trading Settings
TRADING_TICKERS=AAPL,MSFT,NVDA
TRADING_MODE=backtest  # or 'live'
RISK_PER_TRADE=0.02    # 2% of portfolio
PROFIT_TARGET_MULTIPLIER=2.0

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/trading_bot.log
```

---

## Signal Logic

The signal engine weights 3 data sources:
- **Technical Indicators** (40%): RSI, MACD, BB, EMAs
- **Sentiment** (30%): News + Reddit scores
- **Options Flow** (30%): Put/call ratio + unusual activity

Each feeds a confidence-scored decision:

```
Technical Score: -0.3 (bearish RSI)
Sentiment Score: +0.4 (bullish news)
Options Score: +0.2 (call buyers active)

Weighted: (−0.3×0.4) + (0.4×0.3) + (0.2×0.3) = +0.08
Result: HOLD (low momentum, conflicting signals)
```

---

## Safety Overrides

These **always** take priority:

1. **Earnings Risk** 
   - Within 3 days of earnings → HOLD
   - IV crush + gap risk too high

2. **Economic Calendar** 
   - High-impact events (Fed, CPI, NFP) → HOLD
   - Market could move 2-3% in seconds

---

## Development

### Adding a New Signal Source
1. Create function in `src/data_pipeline.py`
2. Add field to `MarketSnapshot` dataclass
3. Update `get_market_snapshot()` to populate it
4. Add evaluation logic in `src/signals.py`

### Running Tests
```bash
pytest tests/ -v
```

### Code Style
- PEP 8 compliant
- Type hints throughout
- Docstrings on public functions

---

## Troubleshooting

### "No API key, skipping" messages
- Ensure `.env` exists and credentials are filled
- Set environment variables or use `.env` file
- API keys are optional (non-critical data sources can skip)

### Slow Downloads
- Price data is cached by yfinance
- First run takes longer as data is fetched
- Subsequent runs reuse cache when possible

### Options Chain Errors
- Not all stocks have options
- thinly-traded stocks may fail silently
- Check `snapshot.options` is not None

---

## Performance

Typical runtime per ticker:
- **Price data**: 1-2 seconds
- **Indicators**: <1 second
- **News fetch**: 2-3 seconds (API dependent)
- **Options chain**: 3-5 seconds
- **Economic calendar**: 2-3 seconds
- **Total**: ~10-15 seconds per ticker

---

## Roadmap

- [ ] Live paper trading with ThinkorSwim API
- [ ] Machine learning signal enhancement
- [ ] Portfolio backtesting engine  
- [ ] Real-time Discord/Slack alerts
- [ ] Web dashboard with live updates
- [ ] Multi-timeframe analysis (1m, 5m, 1h, 4h, daily)

---

## License

Proprietary - smartTrader v2.0

---

## Support

For issues or questions:
1. Check `.env` configuration
2. Verify API keys are valid
3. Check internet connection
4. Review logs in `logs/` directory

---

Generated: March 2026 | Version 2.0
