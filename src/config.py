"""
Configuration Management Module

Loads environment variables and provides centralized settings access.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    print(f"⚠️  Warning: No .env file found at {env_path}")
    print("   Copy .env.example to .env and fill in your credentials")


class Config:
    """Central configuration object"""
    
    # APIs
    NEWS_API_KEY = os.getenv("NEWS_API_KEY", "your_newsapi_key_here")
    REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "your_reddit_client_id")
    REDDIT_SECRET = os.getenv("REDDIT_SECRET", "your_reddit_secret")
    REDDIT_USER = os.getenv("REDDIT_USER", "your_reddit_username")
    
    # Trading
    TRADING_TICKERS = os.getenv("TRADING_TICKERS", "AAPL,MSFT,NVDA").split(",")
    TRADING_MODE = os.getenv("TRADING_MODE", "backtest")  # 'backtest' or 'live'
    RISK_PER_TRADE = float(os.getenv("RISK_PER_TRADE", "0.02"))
    PROFIT_TARGET_MULTIPLIER = float(os.getenv("PROFIT_TARGET_MULTIPLIER", "2.0"))
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "logs/trading_bot.log")
    
    # Feature flags
    USE_EARNINGS_SAFETY = os.getenv("USE_EARNINGS_SAFETY", "true").lower() == "true"
    USE_ECON_CALENDAR_SAFETY = os.getenv("USE_ECON_CALENDAR_SAFETY", "true").lower() == "true"
    USE_OPTIONS_FLOW = os.getenv("USE_OPTIONS_FLOW", "true").lower() == "true"
    
    @classmethod
    def validate(cls) -> bool:
        """Check if critical config is valid"""
        required = ["NEWS_API_KEY", "REDDIT_CLIENT_ID", "REDDIT_SECRET", "REDDIT_USER"]
        all_valid = True
        
        for key in required:
            value = getattr(cls, key)
            if value == f"your_{key.lower()}" or not value:
                print(f"⚠️  WARNING: {key} not configured")
                all_valid = False
        
        return all_valid
    
    @classmethod
    def summary(cls):
        """Print configuration summary"""
        print("\n" + "="*50)
        print("CONFIGURATION SUMMARY")
        print("="*50)
        print(f"Mode:              {cls.TRADING_MODE}")
        print(f"Risk Per Trade:    {cls.RISK_PER_TRADE:.1%}")
        print(f"Profit Target:     {cls.PROFIT_TARGET_MULTIPLIER}x")
        print(f"Earnings Safety:   {'✓' if cls.USE_EARNINGS_SAFETY else '✗'}")
        print(f"Econ Calendar:     {'✓' if cls.USE_ECON_CALENDAR_SAFETY else '✗'}")
        print(f"Options Flow:      {'✓' if cls.USE_OPTIONS_FLOW else '✗'}")
        print(f"Log Level:         {cls.LOG_LEVEL}")
        print("="*50 + "\n")


if __name__ == "__main__":
    Config.summary()
    Config.validate()
