#!/usr/bin/env python3
"""Quick test of scrapers"""

from src.scrapers import run_all_scrapers

print("\n" + "="*60)
print("TESTING SCRAPERS FOR AAPL")
print("="*60 + "\n")

result = run_all_scrapers('AAPL', 'Apple')

print(f"\n{'='*60}")
print(f"RESULTS:")
print(f"{'='*60}")
print(f"News articles:       {len(result.google_news)}")
print(f"Reddit posts:        {result.reddit_mentions}")  
print(f"News sentiment:      {result.news_sentiment:+.2f}")
print(f"Reddit sentiment:    {result.reddit_sentiment:+.2f}")
print(f"Earnings date:       {result.earnings.next_earnings_date if result.earnings else 'N/A'}")
print(f"Options flow signal: {result.options_flow.signal if result.options_flow else 'N/A'}")
print(f"Errors:              {len(result.errors)}")

if result.errors:
    print("\nERRORS:")
    for err in result.errors:
        print(f"  - {err}")

print(f"\n{'='*60}\n")
