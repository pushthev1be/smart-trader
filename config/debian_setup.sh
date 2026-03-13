#!/bin/bash
# ─────────────────────────────────────────────────────
# Trading Bot - Debian Setup Script
# Run this ONCE on your Debian laptop after copying
# the bot files from your flash drive.
#
# Usage:
#   chmod +x setup.sh
#   ./setup.sh
# ─────────────────────────────────────────────────────

set -e  # stop if anything fails

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

ok()   { echo -e "${GREEN}  ✅ $1${NC}"; }
warn() { echo -e "${YELLOW}  ⚠️  $1${NC}"; }
err()  { echo -e "${RED}  ❌ $1${NC}"; exit 1; }
step() { echo -e "\n${YELLOW}── $1 ──${NC}"; }

echo ""
echo "═══════════════════════════════════════"
echo "  TRADING BOT — DEBIAN SETUP"
echo "═══════════════════════════════════════"
echo ""

# ─────────────────────────────────────────
# 1. SYSTEM PACKAGES
# ─────────────────────────────────────────
step "Installing system packages"

sudo apt update -qq
sudo apt install -y \
    python3 \
    python3-pip \
    python3-dev \
    python3-venv \
    curl \
    wget \
    git \
    screen \
    build-essential \
    libssl-dev \
    libffi-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    libblas-dev \
    liblapack-dev \
    gfortran \
    ca-certificates \
    --no-install-recommends

ok "System packages installed"

# ─────────────────────────────────────────
# 2. PYTHON VIRTUAL ENVIRONMENT
# ─────────────────────────────────────────
step "Setting up Python virtual environment"

BOT_DIR="$HOME/tradingbot"
mkdir -p "$BOT_DIR"
cd "$BOT_DIR"

# Use a venv — cleaner than --break-system-packages
python3 -m venv venv
source venv/bin/activate

ok "Virtual environment created at $BOT_DIR/venv"

# ─────────────────────────────────────────
# 3. PYTHON PACKAGES
# ─────────────────────────────────────────
step "Installing Python packages"

pip install --upgrade pip --quiet

pip install \
    yfinance==0.2.38 \
    pandas-ta==0.3.14b \
    requests==2.31.0 \
    beautifulsoup4==4.12.3 \
    lxml==5.1.0 \
    praw==7.7.1 \
    alpaca-trade-api==3.3.2 \
    pandas==2.2.1 \
    numpy==1.26.4 \
    ollama==0.1.8 \
    python-dotenv==1.0.1 \
    --quiet

ok "Python packages installed"

# ─────────────────────────────────────────
# 4. OLLAMA
# ─────────────────────────────────────────
step "Installing Ollama"

if command -v ollama &> /dev/null; then
    warn "Ollama already installed — skipping"
else
    curl -fsSL https://ollama.com/install.sh | sh
    ok "Ollama installed"
fi

# ─────────────────────────────────────────
# 5. PULL MODEL
# ─────────────────────────────────────────
step "Pulling TinyLlama model"

# Check if model already exists (from flash drive copy)
if [ -d "$HOME/.ollama/models/manifests/registry.ollama.ai/library/tinyllama" ]; then
    ok "TinyLlama already present — skipping download"
else
    warn "Model not found — downloading (~600MB, this takes a few minutes)..."
    ollama pull tinyllama
    ok "TinyLlama downloaded"
fi

# ─────────────────────────────────────────
# 6. ENVIRONMENT FILE
# ─────────────────────────────────────────
step "Setting up environment variables"

ENV_FILE="$BOT_DIR/.env"

if [ -f "$ENV_FILE" ]; then
    warn ".env file already exists — skipping"
else
    cat > "$ENV_FILE" << 'EOF'
# ── Alpaca Paper Trading Keys ──
# Get from: https://alpaca.markets → Paper Trading → API Keys
ALPACA_API_KEY=your_alpaca_key_here
ALPACA_API_SECRET=your_alpaca_secret_here

# ── Optional: News API (free tier) ──
# Get from: https://newsapi.org
NEWS_API_KEY=your_newsapi_key_here

# ── Optional: Reddit (uses public scraper by default) ──
REDDIT_CLIENT_ID=your_reddit_client_id
REDDIT_SECRET=your_reddit_secret
REDDIT_USER=your_reddit_username
EOF
    ok ".env file created at $ENV_FILE"
    warn "Open $ENV_FILE and add your Alpaca API keys before running the bot"
fi

# ─────────────────────────────────────────
# 7. STARTUP SCRIPT
# ─────────────────────────────────────────
step "Creating startup script"

cat > "$BOT_DIR/start.sh" << 'EOF'
#!/bin/bash
# ── Trading Bot Startup Script ──
# Starts Ollama and the bot inside a screen session

BOT_DIR="$HOME/tradingbot"
cd "$BOT_DIR"

# Load environment variables
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Activate virtual environment
source venv/bin/activate

# Check Alpaca keys are set
if [ "$ALPACA_API_KEY" = "your_alpaca_key_here" ]; then
    echo "❌ ERROR: Alpaca API keys not set!"
    echo "   Edit $BOT_DIR/.env and add your keys"
    exit 1
fi

echo ""
echo "═══════════════════════════════════════"
echo "  TRADING BOT STARTING"
echo "═══════════════════════════════════════"
echo ""

# Kill any existing screen sessions
screen -X -S tradingbot quit 2>/dev/null || true
screen -X -S ollama quit 2>/dev/null || true

# Start Ollama in background screen
screen -dmS ollama bash -c "ollama serve; exec bash"
echo "  ✅ Ollama started (screen: ollama)"
sleep 3

# Start trading bot in foreground screen
screen -dmS tradingbot bash -c "
    source $BOT_DIR/venv/bin/activate
    cd $BOT_DIR
    export \$(grep -v '^#' .env | xargs)
    python3 llm_brain.py
    exec bash
"
echo "  ✅ Bot started (screen: tradingbot)"
echo ""
echo "  To watch the bot:"
echo "    screen -r tradingbot"
echo ""
echo "  To watch Ollama:"
echo "    screen -r ollama"
echo ""
echo "  To stop everything:"
echo "    ./stop.sh"
echo ""
EOF

chmod +x "$BOT_DIR/start.sh"
ok "start.sh created"

# ─────────────────────────────────────────
# 8. STOP SCRIPT
# ─────────────────────────────────────────
cat > "$BOT_DIR/stop.sh" << 'EOF'
#!/bin/bash
echo "Stopping trading bot..."
screen -X -S tradingbot quit 2>/dev/null && echo "  ✅ Bot stopped" || echo "  ⚠️  Bot was not running"
screen -X -S ollama quit 2>/dev/null && echo "  ✅ Ollama stopped" || echo "  ⚠️  Ollama was not running"
echo "Done."
EOF

chmod +x "$BOT_DIR/stop.sh"
ok "stop.sh created"

# ─────────────────────────────────────────
# 9. AUTO-START ON BOOT (optional)
# ─────────────────────────────────────────
step "Setting up auto-start on boot"

CRON_JOB="@reboot sleep 30 && $BOT_DIR/start.sh >> $BOT_DIR/boot.log 2>&1"

# Check if already in crontab
if crontab -l 2>/dev/null | grep -q "start.sh"; then
    warn "Auto-start already configured — skipping"
else
    (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -
    ok "Auto-start on boot configured via crontab"
fi

# ─────────────────────────────────────────
# 10. VERIFY INSTALLATION
# ─────────────────────────────────────────
step "Verifying installation"

source "$BOT_DIR/venv/bin/activate"

python3 -c "import yfinance; print('  ✅ yfinance')"
python3 -c "import pandas_ta; print('  ✅ pandas_ta')"
python3 -c "import requests; print('  ✅ requests')"
python3 -c "import bs4; print('  ✅ beautifulsoup4')"
python3 -c "import alpaca_trade_api; print('  ✅ alpaca_trade_api')"
python3 -c "import pandas; print('  ✅ pandas')"

command -v ollama &> /dev/null && echo "  ✅ ollama" || err "Ollama not found"

# ─────────────────────────────────────────
# DONE
# ─────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════"
echo "  SETUP COMPLETE"
echo "═══════════════════════════════════════"
echo ""
echo "  Next steps:"
echo ""
echo "  1. Add your Alpaca keys:"
echo "     nano $BOT_DIR/.env"
echo ""
echo "  2. Copy your bot files to $BOT_DIR"
echo "     (data_pipeline.py, scrapers.py, etc.)"
echo ""
echo "  3. Start the bot:"
echo "     cd $BOT_DIR && ./start.sh"
echo ""
echo "  4. Watch it run:"
echo "     screen -r tradingbot"
echo ""
echo "  To detach from screen: Ctrl+A then D"
echo ""
