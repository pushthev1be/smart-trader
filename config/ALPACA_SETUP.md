# Alpaca Trading Setup Guide

## Step-by-Step: Getting Paper Trading API Keys

### Why Alpaca?

- **Free**: Unlimited paper trading with $100k virtual capital
- **Real API**: Same infrastructure used by professionals
- **Market Hours**: Auto-respects US stock market hours
- **Bracket Orders**: Built-in stop loss + take profit
- **Safe**: Extensive risk controls and account protections

---

## Step 1: Create Alpaca Account

1. Go to **https://alpaca.markets**
2. Click **"Get Started"** or **"Sign Up"**
3. Fill in registration:
   - Email
   - Password
   - Full Name
4. Verify your email (check spam folder)
5. Log in

---

## Step 2: Generate API Keys

### ⚠️ Important: Start with Paper Trading

**Never enable live trading** until profitable for 30+ days on paper.

### Steps:

1. **Log into Alpaca dashboard**
2. Click your **Account** (top right corner)
3. Go to **API Keys**
4. Click **"Create New API Key"**

### Form Fields:

| Field | Value |
|-------|-------|
| **Name** | `smartTrader` (or your choice) |
| **Environment** | ✓ Paper Trading (default) |

5. Click **"Create"**

### Copy Your Credentials

You'll see a screen like this:

```
API Key ID (Public):     PK123456abc789xyz
Secret Key (Private):    iK9z8x7y6w5v4u3t2s1r0qPONMLKJIHG
```

⚠️ **Save these immediately** — you won't see the secret again!

---

## Step 3: Add to .env File

Open your `c:\Users\PUSH\smartTrader\.env` and fill in:

```dotenv
ALPACA_API_KEY=PK123456abc789xyz
ALPACA_API_SECRET=iK9z8x7y6w5v4u3t2s1r0qPONMLKJIHG
LIVE_TRADING=false
```

✅ Always keep `LIVE_TRADING=false` for now.

---

## Step 4: Verify Connection

Test your credentials in a terminal:

```bash
cd c:\Users\PUSH\smartTrader
python -c "from src.broker import AlpacaBroker; broker = AlpacaBroker(); broker.print_portfolio_summary()"
```

Expected output:
```
==================================================
  PORTFOLIO SUMMARY  🟡 PAPER
==================================================
  Equity:       $100,000.00
  Cash:         $100,000.00
  Buying Power: $100,000.00
  Daily P/L:    $0.00 (+0.00%)
  Positions:    0/5
==================================================
```

If you see this ✅ **Connection successful!**

---

## Paper Trading FAQ

### Q: How much capital do I get?
**A:** $100,000 in virtual capital. It resets daily, so you can practice unlimited.

### Q: Can I trade all day?
**A:** No — US market hours only (9:30 AM - 4:00 PM ET, Mon-Fri). Bot auto-respects market hours.

### Q: What fees do I pay?
**A:** Zero fees for paper trading. No commission, no spreads, completely free.

### Q: How do I switch to live trading?
**A:** ⚠️ **Only when profitable on paper for 30+ days:**
1. Deposit real money to Alpaca
2. Change in `.env`: `LIVE_TRADING=true`
3. Verify you have live API keys configured
4. **Double-check everything** before first live trade

### Q: What if I lose all the paper money?
**A:** It resets the next day. Practice more on paper!

---

## Risk Management (Built-in)

The bot has automatic safeguards:

| Safeguard | Limit | Reason |
|-----------|-------|--------|
| **Max Position Size** | 10% of portfolio | No single trade wipes you out |
| **Daily Loss Limit** | 3% | Stop trading if down $3k on a $100k account |
| **Max Open Positions** | 5 trades | Diversification + manageable |
| **Auto Stop Loss** | 2% below entry | Automatic exit on small loss |
| **Auto Take Profit** | 4% above entry | Lock in gains (2:1 risk/reward) |

---

## Troubleshooting

### Error: "API keys not set"
**Solution:** Verify `.env` file exists and has correct format:
```bash
# Check file exists
ls c:\Users\PUSH\smartTrader\.env

# Check content
type c:\Users\PUSH\smartTrader\.env | grep ALPACA
```

### Error: "Connection refused" or "Network error"
**Solution:** 
1. Check internet connection
2. Verify Alpaca servers are up: https://status.alpaca.markets
3. Try again in 5 minutes

### Error: "Invalid API key"
**Solution:**
1. Go back to Alpaca dashboard → Account → API Keys
2. Verify you copied the full key (no spaces)
3. Check for typos
4. If still failing, regenerate new keys

### Error: "Market is closed"
**Solution:** This is expected outside market hours (9:30 AM - 4:00 PM ET, Mon-Fri). Bot prevents trading when market is closed — this is a safety feature!

### Error: "Insufficient buying power"
**Solution:** Position was too large for account. Check:
1. You have $100k+ in account
2. No other open positions using capital
3. Max position size is 10% ($10,000 max per trade)

---

## Live Trading Checklist

**Only do this after 30+ days of profitable paper trading:**

- [ ] Consistently profitable on paper (>+2% per week)
- [ ] Understand all risk controls in `src/broker.py`
- [ ] Read Alpaca's terms at https://alpaca.markets
- [ ] Deposited real money to account
- [ ] Notified Alpaca to enable live trading
- [ ] Obtained new live API keys (separate from paper keys)
- [ ] Updated `.env` with live keys
- [ ] Verified `LIVE_TRADING=true` in `.env`
- [ ] Ran full test suite on paper mode first
- [ ] Started with SMALL position sizes (1-2% max)
- [ ] Monitored first 10 trades closely

---

## Documentation

- [../README.md](../README.md) — Main project guide  
- [../config/SETUP_CHECKLIST.md](../config/SETUP_CHECKLIST.md) — All setup steps
- [../src/broker.py](../src/broker.py) — Broker code with detailed comments
- [../src/signals.py](../src/signals.py) — Signal engine

---

## Support

For issues:
1. Check logs: `logs/trades.log`
2. Verify API keys in `.env`
3. Check Alpaca API status
4. Review error messages carefully (they're descriptive)

---

**Ready to trade?** Run:
```bash
python main.py --ticker AAPL --mode live
```

Generated: March 2026 | smartTrader v2.0
