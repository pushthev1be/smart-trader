#!/usr/bin/env python3
"""Quick test of LLM brain"""

from src.llm_brain import make_decision

print("\n" + "="*60)
print("TESTING LLM BRAIN")
print("="*60 + "\n")

snapshot = {
    'ticker': 'AAPL',
    'price': 227.5,
    'sma_20': 225.0,
    'sma_50': 220.0,
    'rsi': 65.0,
    'bb_upper': 230.0,
    'bb_lower': 220.0,
    'macd': 2.5,
    'short_interest': {
        'short_float_pct': 1.5,
        'squeeze_potential': 'MEDIUM',
        'short_days_to_cover': 3.5
    },
    'earnings_days': 30,
    'skip_reason': None
}

scraper = {
    'news_sentiment': -0.25,
    'reddit_sentiment': -0.53,
    'options_signal': 'NEUTRAL',
    'earnings': {
        'next_date': '2026-04-28',
        'days_until': 51,
        'target_price': 235.0,
        'recommendation': 'BUY',
        'too_close': False
    }
}

signal = {
    'action': 'BUY',
    'confidence': 0.78
}

risk = {
    'approved': True,  # Must be approved by risk manager
    'stop_loss': 222.0,
    'take_profit': 235.0,
    'qty': 6.5,
    'risk_amount': 36.0,
    'reason': None
}

print("Scenario: AAPL BUY signal (78% confidence)")
print(f"  Price: $227.50")
print(f"  Signal: BUY at 78% confidence")
print(f"  News sentiment: -0.25 (slightly bearish)")
print(f"  Reddit sentiment: -0.53 (moderately bearish)")
print()

decision = make_decision(snapshot, scraper, signal, risk)

print(f"{'='*60}")
print(f"LLM DECISION:")
print(f"{'='*60}")
print(f"Action:      {decision.action}")
print(f"Confidence:  {decision.confidence:.0%}")
print(f"Entry Price: ${decision.entry_price:.2f}")
print(f"Stop Loss:   ${decision.stop_loss:.2f}")
print(f"Take Profit: ${decision.take_profit:.2f}")

if decision.reasoning:
    print(f"\nReasoning:")
    for line in decision.reasoning.split('\n')[:5]:
        if line.strip():
            print(f"  {line}")

print(f"\n{'='*60}\n")
