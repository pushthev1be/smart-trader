"""
smartTrader - Main Entry Point
================================
Unified trading bot with multi-source market intelligence.

Usage:
    python main.py --ticker AAPL
    python main.py --tickers "AAPL,MSFT,NVDA"
    python main.py --backtest
"""

import argparse
import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.data_pipeline import get_market_snapshot, snapshot_to_dict
from src.signals import generate_trade_signal
from src.scrapers import run_all_scrapers


def main():
    parser = argparse.ArgumentParser(
        description="smartTrader - Intelligent Automated Trading System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --ticker AAPL              # Analyze single stock (APIs)
  python main.py --ticker AAPL --use-scrapers  # Use free scrapers instead
  python main.py --tickers AAPL,MSFT        # Multiple stocks
  python main.py --backtest                 # Run backtesting
        """
    )
    
    parser.add_argument(
        "--ticker",
        type=str,
        help="Single ticker to analyze (e.g., AAPL)"
    )
    parser.add_argument(
        "--tickers",
        type=str,
        help="Multiple tickers comma-separated (e.g., AAPL,MSFT,NVDA)"
    )
    parser.add_argument(
        "--use-scrapers",
        action="store_true",
        help="Use web scrapers instead of APIs (free, no keys needed)"
    )
    parser.add_argument(
        "--backtest",
        action="store_true",
        help="Run backtesting mode"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="json",
        choices=["json", "table", "verbose"],
        help="Output format"
    )
    
    args = parser.parse_args()
    
    # Determine tickers to process
    tickers = []
    if args.ticker:
        tickers = [args.ticker.upper()]
    elif args.tickers:
        tickers = [t.strip().upper() for t in args.tickers.split(",")]
    else:
        tickers = ["AAPL"]  # Default
    
    print(f"\n{'='*60}")
    print(f"  smartTrader v2.0 - Market Analysis Engine")
    if args.use_scrapers:
        print(f"  Mode: FREE SCRAPERS (no API keys needed)")
    else:
        print(f"  Mode: API-based (NewsAPI, yfinance, etc.)")
    print(f"{'='*60}\n")
    
    results = {}
    
    for ticker in tickers:
        print(f"\n[{ticker}] Fetching market snapshot...")
        print("-" * 60)
        
        try:
            # Get market data (APIs or scrapers)
            if args.use_scrapers:
                print(f"  Scraping from: Google News, Yahoo, Reddit, StockAnalysis, Unusual Whales...")
                from src.scrapers import result_to_dict
                
                scraper_result = run_all_scrapers(ticker)
                scraper_dict = result_to_dict(scraper_result) if scraper_result else None
                
                # For scrapers, we don't have technical indicators or price
                # Create minimal snapshot dict from scraper data
                snapshot_dict = {
                    "ticker": ticker,
                    "price": 0.0,  # Not available from scrapers
                    "indicators": {},
                    "options_flow": scraper_dict.get("options_flow", {}) if scraper_dict else {},
                    "short_interest": {},
                    "skip_reason": None,
                }
                
                signal = generate_trade_signal(snapshot_dict, scraper_dict)
            else:
                # Use API-based data pipeline
                from src.scrapers import result_to_dict
                
                snapshot = get_market_snapshot(ticker)
                snapshot_dict = snapshot_to_dict(snapshot)
                
                # Also run scrapers for sentiment/news/options data
                try:
                    scraper_result = run_all_scrapers(ticker)
                    scraper_dict = result_to_dict(scraper_result) if scraper_result else None
                except:
                    scraper_dict = None
                
                signal = generate_trade_signal(snapshot_dict, scraper_dict)
            
            # Package results
            from src.signals import signal_to_dict, print_signal_report
            result = {
                "signal": signal_to_dict(signal),
            }
            
            results[ticker] = result
            
            # Output formatting
            if args.output == "json":
                print(json.dumps(result, indent=2))
            elif args.output == "table":
                print_signal_report(signal)
            elif args.output == "verbose":
                print_signal_report(signal)
                print("\nFull JSON output:")
                print(json.dumps(result, indent=2))
            
            print("="*60)
            
        except Exception as e:
            import traceback
            print(f"\n❌ Error analyzing {ticker}: {str(e)}\n")
            traceback.print_exc()
            results[ticker] = {"error": str(e)}
    
    # Summary
    print(f"\n{'='*60}")
    print("ANALYSIS COMPLETE")
    print(f"{'='*60}\n")
    
    for ticker, result in results.items():
        if "error" in result:
            print(f"{ticker}: ❌ Failed - {result['error']}")
        else:
            action = result["signal"]["action"]
            confidence = result["signal"]["confidence"]
            emoji = "🟢" if action == "BUY" else "🔴" if action == "SELL" else "🟡"
            print(f"{ticker}: {emoji} {action} (Confidence: {confidence:.0%})")
    
    print()


if __name__ == "__main__":
    main()
