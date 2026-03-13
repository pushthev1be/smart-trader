#!/usr/bin/env python3
"""Check live signals for why bot isn't trading"""

from src.data_pipeline import get_market_snapshot, snapshot_to_dict
from src.signals import generate_trade_signal, BUY_THRESHOLD, SELL_THRESHOLD
from src.scrapers import run_all_scrapers, result_to_dict

ticker = 'AAPL'
print(f"\n{'='*60}")
print(f"LIVE SIGNAL CHECK: {ticker}")
print(f"{'='*60}\n")

# Get data
snapshot = get_market_snapshot(ticker, 'Apple')
scraper = run_all_scrapers(ticker, 'Apple')

# Convert to dicts using proper conversion functions
snapshot_dict = snapshot_to_dict(snapshot)
scraper_dict = result_to_dict(scraper) if scraper else None

# Generate signal
signal = generate_trade_signal(snapshot_dict, scraper_dict)

print(f"Price: ${snapshot.price:.2f}")
rsi_str = f"{snapshot.rsi:.1f}" if snapshot.rsi else 'N/A'
print(f"RSI: {rsi_str}")
ema_str = f"${snapshot.ema_21:.2f}" if snapshot.ema_21 else 'N/A'
print(f"EMA21: {ema_str}")
if snapshot.ema_21:
    print(f"Price > EMA21: {snapshot.price > snapshot.ema_21}")
print(f"News sentiment: {snapshot.news_sentiment_score:+.2f}")
print(f"Reddit sentiment: {snapshot.reddit_sentiment_score:+.2f}")
print()
print(f"SIGNAL: {signal.action}")
print(f"CONFIDENCE: {signal.confidence:.0%}")
print(f"SCORE: {signal.raw_score:.2f}")
print(f"BUY_THRESHOLD: {BUY_THRESHOLD}")
print(f"WOULD TRADE: {'YES' if signal.confidence >= BUY_THRESHOLD and signal.action == 'BUY' else 'NO'}")

if signal.reasoning:
    print(f"\nReasoning:")
    for reason in signal.reasoning[:5]:
        print(f"  - {reason}")

print(f"\n{'='*60}\n")
