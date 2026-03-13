# Debian Deployment Guide

**Target:** Running smartTrader on a Debian/Ubuntu laptop with zero headaches

**Method:** Automated setup script + virtual environment isolation

---

## ⚠️ Why This Matters

Deploying to Linux is different from Windows. Here are the problems we solve:

| Problem | Why | Solution |
|---------|-----|----------|
| Python version mismatch | PC might have 3.11, laptop 3.10 | Virtual environment isolates Python per project |
| Package conflicts | `pip install` globally breaks Debian's package manager | `venv` keeps smartTrader in its own sandbox |
| Missing system libraries | Debian is minimal — might be missing C libraries needed by pandas-ta | Setup script installs them all upfront |
| Ollama executable transfer | Can't just copy Ollama.exe from Windows to Debian | Script installs fresh Ollama on laptop |
| Manual setup errors | 20+ steps, high chance of mistakes | Fully automated setup.sh (one command) |

**Result:** First-try reliability. No "works on my machine" problems.

---

## 🚀 The Process (3 Steps)

### Step 1: Prepare Flash Drive

On your **Windows PC**:

```bash
# Create a folder on USB drive
D:\smarttrader_deploy\

# Copy 6 bot files:
D:\smarttrader_deploy\
├── data_pipeline.py
├── scrapers.py
├── signals.py
├── risk_manager.py
├── llm_brain.py
└── config.py

# Also copy the setup script:
D:\smarttrader_deploy\
└── setup.sh          ← from config/debian_setup.sh
```

**That's it.** Everything else is installed on the laptop.

---

### Step 2: Run Setup Script on Debian Laptop

Insert USB drive, then open terminal and run:

```bash
# 1. Make the script executable
chmod +x /media/YOUR_USERNAME/YOUR_DRIVE/setup.sh

# 2. Run it (this takes 5-10 minutes)
/media/YOUR_USERNAME/YOUR_DRIVE/setup.sh
```

What the script does automatically:
- ✅ Updates system packages
- ✅ Installs Python 3 + dev tools
- ✅ Creates isolated virtual environment at `~/tradingbot/venv/`
- ✅ Installs all 11 Python packages (yfinance, pandas, alpaca-trade-api, ollama, etc.)
- ✅ Downloads and installs Ollama
- ✅ Pulls TinyLlama model (~600MB)
- ✅ Creates `.env` file template
- ✅ Creates `start.sh` and `stop.sh` scripts
- ✅ Configures auto-start on boot (crontab)
- ✅ Verifies everything works

**Output if successful:**
```
═══════════════════════════════════════
  TRADING BOT — DEBIAN SETUP
═══════════════════════════════════════

── Installing system packages ──
  ✅ System packages installed

── Setting up Python virtual environment ──
  ✅ Virtual environment created at /home/user/tradingbot/venv

── Installing Python packages ──
  ✅ Python packages installed

[... more checks ...]

── Verifying installation ──
  ✅ yfinance
  ✅ pandas_ta
  ✅ requests
  ✅ beautifulsoup4
  ✅ alpaca_trade_api
  ✅ pandas
  ✅ ollama

═══════════════════════════════════════
  SETUP COMPLETE
═══════════════════════════════════════

  Next steps:
  1. Add your Alpaca keys:
     nano ~/tradingbot/.env
  2. Copy your bot files to ~/tradingbot/
  3. Start the bot:
     cd ~/tradingbot && ./start.sh
```

---

### Step 3: Configure & Run

#### 3a. Add API Keys

```bash
# Edit the environment file
nano ~/tradingbot/.env
```

Add your Alpaca keys:
```
ALPACA_API_KEY=your_actual_key_here
ALPACA_API_SECRET=your_actual_secret_here
```

Save: `Ctrl+O`, Enter, `Ctrl+X`

#### 3b. Copy Bot Files

```bash
# Copy the 6 Python files from USB to tradingbot directory
cp /media/YOUR_USERNAME/YOUR_DRIVE/*.py ~/tradingbot/

# Verify they're there
ls -la ~/tradingbot/
```

Expected output:
```
-rw-r--r-- user user  8.2K  data_pipeline.py
-rw-r--r-- user user 12.1K  scrapers.py
-rw-r--r-- user user  7.3K  signals.py
-rw-r--r-- user user  9.8K  risk_manager.py
-rw-r--r-- user user 15.2K  llm_brain.py
-rw-r--r-- user user  3.1K  config.py
drwxr-xr-x user user       venv/
-rw-r--r-- user user  0.5K  .env
-rwxr-xr-x user user  1.2K  start.sh
-rwxr-xr-x user user  0.3K  stop.sh
```

#### 3c. Start The Bot

```bash
cd ~/tradingbot
./start.sh
```

Output:
```
═══════════════════════════════════════
  TRADING BOT STARTING
═══════════════════════════════════════

  ✅ Ollama started (screen: ollama)
  ✅ Bot started (screen: tradingbot)

  To watch the bot:
    screen -r tradingbot
  To watch Ollama:
    screen -r ollama
  To stop everything:
    ./stop.sh
```

**That's it!** Bot is trading now.

---

## 📊 Monitoring While Trading

### Option 1: Watch Live Output

```bash
# See the bot's live decisions (best option)
screen -r tradingbot

# See Ollama's LLM reasoning
screen -r ollama

# Detach without stopping: Ctrl+A then D
```

### Option 2: Check Trade Journal

```bash
# See every trade in real-time
tail -f ~/tradingbot/logs/trade_journal.json

# Pretty-print the last 5 trades
tail -5 ~/tradingbot/logs/trade_journal.json | jq .
```

### Option 3: Check Bot Logs

```bash
# Full event log
tail -f ~/tradingbot/logs/bot.log

# Search for errors
grep ERROR ~/tradingbot/logs/bot.log
```

---

## 🛑 Stopping The Bot

```bash
cd ~/tradingbot
./stop.sh
```

Output:
```
Stopping trading bot...
  ✅ Bot stopped
  ✅ Ollama stopped
Done.
```

---

## 🔧 Troubleshooting

### Problem: "Permission denied" when running setup.sh

**Fix:**
```bash
chmod +x /path/to/setup.sh
```

### Problem: "Package xyz not found" during Python install

This means pip is trying to install packages but internet is down or source is blocked.

**Fix:**
```bash
# Check internet
ping google.com

# Or re-run setup.sh (it will retry)
./setup.sh
```

### Problem: "ModuleNotFoundError: No module named 'alpaca_trade_api'"

This means the virtual environment isn't active.

**Fix:**
```bash
# Activate it manually (rare, script does this)
source ~/tradingbot/venv/bin/activate

# Then run the bot
python3 llm_brain.py
```

### Problem: "Ollama: command not found"

Ollama didn't install. Re-run the setup script:
```bash
./setup.sh
```

Or install manually:
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull tinyllama
```

### Problem: Bot runs but LLM is slow/offline

**Check Ollama is running:**
```bash
screen -r ollama
# Should show: "listening on 127.0.0.1:11434"
```

**Restart Ollama:**
```bash
./stop.sh
./start.sh
```

**Or disable LLM and use signal engine fallback:**
Edit `~/tradingbot/llm_brain.py`, set:
```python
USE_LLM = False
```

### Problem: No trades are happening (signal engine not generating signals)

**Check signal generation:**
```bash
cd ~/tradingbot
source venv/bin/activate
python3 -c "from signals import generate_trade_signal; from data_pipeline import get_market_snapshot; snap = get_market_snapshot('AAPL'); sig = generate_trade_signal(snap); print(sig)"
```

If this shows "HOLD" for all tickers, the signal thresholds might be too strict.

**Adjust in `~/tradingbot/signals.py`:**
```python
BUY_THRESHOLD = 0.55   # Lower = more trades
SELL_THRESHOLD = -0.55
```

### Problem: Alpaca connection failing

**Verify keys are set:**
```bash
cat ~/tradingbot/.env | grep ALPACA
```

Should show actual keys, not "your_alpaca_key_here"

**Test Alpaca connection:**
```bash
cd ~/tradingbot
source venv/bin/activate
python3 -c "from alpaca_trade_api import REST; api = REST(); print(api.get_account())"
```

If it works: account info displays
If it fails: double-check keys and internet connection

---

## 🔄 Auto-Start on Boot

The setup script configured auto-start via `crontab`. When the laptop reboots, the bot starts automatically after 30 seconds.

**To disable auto-start:**
```bash
crontab -e
# Find the line with "start.sh" and delete it
# Save: Ctrl+O, Enter, Ctrl+X
```

**To enable auto-start manually:**
```bash
crontab -e
# Add this line:
@reboot sleep 30 && ~/tradingbot/start.sh >> ~/tradingbot/boot.log 2>&1
# Save
```

**Check if auto-start is configured:**
```bash
crontab -l | grep start.sh
```

---

## 📈 Performance Verification

After the bot has traded for 1-2 hours:

```bash
# Check trade count
jq 'length' ~/tradingbot/logs/trade_journal.json

# Check win rate
jq '[.[] | select(.outcome=="WIN")] | length' ~/tradingbot/logs/trade_journal.json

# Calculate win rate percentage
echo "scale=2; $(jq '[.[] | select(.outcome=="WIN")] | length' ~/tradingbot/logs/trade_journal.json) * 100 / $(jq 'length' ~/tradingbot/logs/trade_journal.json)" | bc
```

**Expected after 1 day:**
- 10-20 trades
- 50-70% win rate
- P&L between -2% and +5%

If results look bad, check:
1. Are Alpaca keys correct?
2. Is Ollama running? (`screen -r ollama`)
3. Are tickers tradeable? (AAPL, TSLA, NVDA typically trade well)

---

## 🎯 What You Have Now

**On the Debian laptop:**
```
~/tradingbot/                    ← Main bot directory
├── venv/                        ← Isolated Python (completely separate from system)
├── data_pipeline.py             ← Component 1
├── scrapers.py                  ← Component 2
├── signals.py                   ← Component 3
├── risk_manager.py              ← Component 4
├── llm_brain.py                 ← Component 5
├── config.py                    ← Configuration
├── .env                         ← API keys (created by setup)
├── start.sh                     ← Start script (created by setup)
├── stop.sh                      ← Stop script (created by setup)
├── logs/
│   ├── trade_journal.json       ← Every trade logged here
│   ├── bot.log                  ← System events
│   └── boot.log                 ← Auto-start log
└── .ollama/                     ← LLM models (auto-downloaded)
```

**Completely isolated:** Nothing in `venv/` affects the rest of Debian. You can install other Python projects without conflicts.

**Auto-starts on reboot:** Cron job at `@reboot` starts everything automatically.

**Easy to stop:** `./stop.sh` cleans everything up.

---

## 🚀 Next Steps

1. **Run setup.sh** ← Do this first
2. **Add Alpaca keys** to `.env`
3. **Copy bot files** from USB
4. **Start the bot** with `./start.sh`
5. **Monitor** with `screen -r tradingbot`
6. **Review trades** after 24 hours in `trade_journal.json`
7. **Adjust if needed** (thresholds, risk, tickers)
8. **Paper trade for 30+ days** before going live

**Questions?** Check the logs:
```bash
tail -50 ~/tradingbot/logs/bot.log
```

---

## 📞 Quick Reference

| Task | Command |
|------|---------|
| Start bot | `cd ~/tradingbot && ./start.sh` |
| Stop bot | `cd ~/tradingbot && ./stop.sh` |
| Watch trading | `screen -r tradingbot` |
| Watch LLM | `screen -r ollama` |
| View trades | `tail -f ~/tradingbot/logs/trade_journal.json` |
| Check errors | `grep ERROR ~/tradingbot/logs/bot.log` |
| Add API keys | `nano ~/tradingbot/.env` |
| Edit thresholds | `nano ~/tradingbot/signals.py` |
| Auto-start on boot | `crontab -l` (verify it's there) |
| Disable auto-start | `crontab -e` (remove the line) |

---

**You're ready. Let it trade. 🚀**
