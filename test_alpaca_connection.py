#!/usr/bin/env python3
"""
Test Alpaca Paper Trading Connection

Verifies that your API keys are valid and shows account details.

Usage:
    python test_alpaca_connection.py

This script:
  1. Reads ALPACA_API_KEY and ALPACA_API_SECRET from .env
  2. Connects to Alpaca paper trading API
  3. Retrieves account information
  4. Shows equity, buying power, and trading status
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

ALPACA_API_KEY = os.getenv("ALPACA_API_KEY")
ALPACA_API_SECRET = os.getenv("ALPACA_API_SECRET")


def test_connection():
    """Test Alpaca connection and display account info."""
    
    print("\n" + "="*60)
    print("  ALPACA PAPER TRADING — CONNECTION TEST")
    print("="*60 + "\n")
    
    # ─────────────────────────────────────────
    # 1. Check for API keys
    # ─────────────────────────────────────────
    print("✓ Checking for API keys...")
    
    if not ALPACA_API_KEY or ALPACA_API_KEY == "your_alpaca_api_key_here":
        print("  ❌ ALPACA_API_KEY not set or placeholder value")
        print("\n  Fix: Edit .env and add your actual API key")
        print("       Get from: https://alpaca.markets → Account → API Keys")
        return False
    
    if not ALPACA_API_SECRET or ALPACA_API_SECRET == "your_alpaca_api_secret_here":
        print("  ❌ ALPACA_API_SECRET not set or placeholder value")
        print("\n  Fix: Edit .env and add your actual API secret")
        print("       Get from: https://alpaca.markets → Account → API Keys")
        return False
    
    print("  ✅ API keys found in .env")
    
    # ─────────────────────────────────────────
    # 2. Import Alpaca library
    # ─────────────────────────────────────────
    print("\n✓ Importing Alpaca library...")
    
    try:
        from alpaca_trade_api import REST
        print("  ✅ alpaca-trade-api imported")
    except ImportError:
        print("  ❌ alpaca-trade-api not installed")
        print("\n  Fix: pip install alpaca-trade-api")
        return False
    
    # ─────────────────────────────────────────
    # 3. Connect to Alpaca
    # ─────────────────────────────────────────
    print("\n✓ Connecting to Alpaca paper trading API...")
    
    try:
        api = REST(
            key_id=ALPACA_API_KEY,
            secret_key=ALPACA_API_SECRET,
            base_url="https://paper-api.alpaca.markets",  # Paper trading
        )
        print("  ✅ Connected to paper-api.alpaca.markets")
    except Exception as e:
        print(f"  ❌ Connection failed: {e}")
        print("\n  Possible causes:")
        print("    - Invalid API key/secret")
        print("    - No internet connection")
        print("    - Alpaca service down (check status.alpaca.markets)")
        return False
    
    # ─────────────────────────────────────────
    # 4. Retrieve account information
    # ─────────────────────────────────────────
    print("\n✓ Retrieving account information...")
    
    try:
        account = api.get_account()
        print("  ✅ Account data retrieved")
    except Exception as e:
        print(f"  ❌ Failed to retrieve account: {e}")
        return False
    
    # ─────────────────────────────────────────
    # 5. Display account details
    # ─────────────────────────────────────────
    print("\n" + "-"*60)
    print("  ACCOUNT DETAILS")
    print("-"*60)
    
    print(f"\n  Account ID:         {account.account_number}")
    print(f"  Status:             {account.status}")
    print(f"  Account Type:       {'Paper Trading' if account.trading_type == 'paper' else 'Live Trading'}")
    print(f"  \n  Equity:             ${float(account.equity):,.2f}")
    print(f"  Cash:               ${float(account.cash):,.2f}")
    print(f"  Buying Power:       ${float(account.buying_power):,.2f}")
    
    if account.equity:
        cash_pct = (float(account.cash) / float(account.equity)) * 100
        print(f"  Cash as % of Equity: {cash_pct:.1f}%")
    
    print(f"\n  Account Created:    {account.created_at}")
    print(f"  Day Trade Buying Power: ${float(account.daytrading_buying_power):,.2f}")
    
    # ─────────────────────────────────────────
    # 6. Check trading enabled
    # ─────────────────────────────────────────
    print("\n" + "-"*60)
    print("  TRADING STATUS")
    print("-"*60)
    
    if account.trading_suspended_by_user:
        print("\n  ⚠️  Trading suspended by user")
        return False
    
    if not account.trade_suspended_by_user:
        print("\n  ✅ Trading enabled")
    else:
        print("\n  ❌ Trading suspended")
        return False
    
    # ─────────────────────────────────────────
    # 7. Test a simple request
    # ─────────────────────────────────────────
    print("\n✓ Testing market connectivity...")
    
    try:
        barset = api.get_barset('AAPL', 'minute', limit=1)
        if 'AAPL' in barset:
            latest_bar = barset['AAPL'][0]
            print(f"  ✅ Market data working ({latest_bar.c} @ {latest_bar.t})")
        else:
            print("  ⚠️  Got data but AAPL not in response (market closed?)")
    except Exception as e:
        print(f"  ⚠️  Could not fetch market data: {e}")
        print("     (This is OK if market is closed)")
    
    # ─────────────────────────────────────────
    # SUCCESS
    # ─────────────────────────────────────────
    print("\n" + "="*60)
    print("  ✅ CONNECTION VERIFIED!")
    print("="*60)
    print("\nYour Alpaca paper trading account is ready.")
    print("\nNext steps:")
    print("  1. Start the bot:  python src/llm_brain.py")
    print("  2. Monitor trades: tail -f logs/trade_journal.json")
    print("  3. Paper trade for 30+ days")
    print("  4. Once profitable, go live (if desired)")
    print("\n")
    
    return True


if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)
