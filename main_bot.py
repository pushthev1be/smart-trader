#!/usr/bin/env python3
"""
smartTrader Main Bot — Live Paper Trading with Alpaca

This is the production trading bot that:
  1. Connects to Alpaca API
  2. Scans tickers every 60 seconds
  3. Generates signals from 5 components
  4. Places real orders (paper trading)
  5. Logs all trades to trade_journal.json

Usage:
    python main_bot.py
"""

import os
import sys
import time
import logging
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our components
from src.executor import TradingExecutor
from src.data_pipeline import get_market_snapshot

# ─────────────────────────────────────────────
# LOGGING SETUP
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(message)s',
    handlers=[
        logging.FileHandler('logs/bot.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

log = logging.getLogger("MAIN_BOT")

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────

TICKERS = os.getenv("TRADING_TICKERS", "AAPL,MSFT,NVDA,TSLA").split(",")
LIVE_TRADING = os.getenv("LIVE_TRADING", "false").lower() == "true"
SCAN_INTERVAL = 60  # seconds between scans

# ─────────────────────────────────────────────
# MAIN BOT
# ─────────────────────────────────────────────

class TradingBot:
    """
    Main trading bot loop.
    
    Connects to Alpaca and executes trades.
    """
    
    def __init__(self):
        """Initialize the bot with executor and settings."""
        self.tickers = [t.strip().upper() for t in TICKERS]
        
        # Initialize trading executor (connects to Alpaca)
        try:
            self.executor = TradingExecutor(
                enable_live_trading=LIVE_TRADING,
                starting_equity=100_000  # Paper account size
            )
            log.info("[OK] Trading executor initialized")
            
            mode = "[LIVE TRADING]" if LIVE_TRADING else "[PAPER TRADING]"
            log.info(f"Trading mode: {mode}")
            
        except Exception as e:
            log.info(f"[ERROR] Failed to initialize executor: {e}")
            sys.exit(1)
        
        self.trades_today = 0
        self.pnl_today = 0.0
    
    def scan_ticker(self, ticker: str):
        """
        Scan a single ticker:
        1. Fetch market data
        2. Generate signal
        3. Place order if approved
        """
        try:
            log.info(f"[SCAN] {ticker}")
            
            result = self.executor.analyze_and_trade(ticker)
            
            if result:
                order = result.get("order")
                
                if order:
                    action = order.get("action", "HOLD")
                    pnl = order.get("pnl", 0)
                    
                    if action != "HOLD":
                        self.trades_today += 1
                        self.pnl_today += pnl
                        
                        log.info(f"[TRADE] {ticker} {action} | P&L: ${pnl:+.2f}")
                    else:
                        log.info(f"[HOLD] {ticker} HOLD")
                else:
                    log.info(f"[PASS] {ticker} No trading opportunity")
                    
        except Exception as e:
            log.error(f"[ERROR] Error scanning {ticker}: {e}")
    
    def run(self):
        """
        Main bot loop.
        Scans all tickers every SCAN_INTERVAL seconds.
        """
        log.info("[START] TRADING BOT STARTED")
        log.info(f"[CONFIG] Tickers: {', '.join(self.tickers)}")
        log.info(f"[CONFIG] Interval: {SCAN_INTERVAL}s")
        log.info(f"[CONFIG] Scan count: Unlimited")
        log.info("")
        
        scan_count = 0
        
        try:
            while True:
                scan_count += 1
                timestamp = datetime.now().strftime("%H:%M:%S")
                
                log.info(f"\n{'='*60}")
                log.info(f"[SCAN #{scan_count}] — {timestamp}")
                log.info(f"{'='*60}")
                
                # Scan each ticker
                for ticker in self.tickers:
                    self.scan_ticker(ticker)
                    time.sleep(2)  # Small delay between tickers
                
                # Log daily summary every 5 scans
                if scan_count % 5 == 0:
                    log.info(f"\n[SUMMARY] Daily Summary (so far)")
                    log.info(f"[SUMMARY] Trades: {self.trades_today}")
                    log.info(f"[SUMMARY] P&L: ${self.pnl_today:+.2f}")
                
                # Wait for next scan
                log.info(f"\n[WAIT] Waiting {SCAN_INTERVAL}s for next scan...")
                time.sleep(SCAN_INTERVAL)
        
        except KeyboardInterrupt:
            log.info("\n\n[STOP] Interrupted by user")
            log.info(f"[FINAL] {self.trades_today} trades, ${self.pnl_today:+.2f} P&L")
            sys.exit(0)
        
        except Exception as e:
            log.error(f"\n\n[FATAL] Fatal error: {e}")
            sys.exit(1)


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "="*60)
    print("  smartTrader v2.0")
    print("  AI Trading Bot with Alpaca Integration")
    print("="*60 + "\n")
    
    # Check for API keys
    if not os.getenv("ALPACA_API_KEY") or os.getenv("ALPACA_API_KEY").startswith("your"):
        print("[ERROR] Alpaca API keys not configured\n")
        print("   1. Copy .env.example to .env")
        print("   2. Add your Alpaca keys:")
        print("      ALPACA_API_KEY=your_actual_key")
        print("      ALPACA_API_SECRET=your_actual_secret")
        print("   3. Run this script again\n")
        sys.exit(1)
    
    # Create logs directory
    Path("logs").mkdir(exist_ok=True)
    
    # Start bot
    bot = TradingBot()
    bot.run()
