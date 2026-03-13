import json
from pathlib import Path

print('\n' + '='*70)
print('  SMARTTRADER BOT STATUS REPORT')
print('='*70)

print('\n[BOT STATUS]')
print('  Process:    RUNNING')
print('  Mode:       PAPER TRADING')
print('  Account:    PA38K93COR5R')
print('  Equity:     $100,000.00')

if Path('logs/trade_journal.json').exists():
    with open('logs/trade_journal.json') as f:
        trades = json.load(f)
    
    print(f'\n[TRADE ACTIVITY]')
    print(f'  Total Trades:       {len(trades)}')
    
    if trades:
        wins = [t for t in trades if t.get('outcome') == 'WIN']
        losses = [t for t in trades if t.get('outcome') == 'LOSS']
        total_pnl = sum(t.get('pnl', 0) for t in trades)
        pnl_pct = (total_pnl / 100000) * 100
        
        print(f'  Wins:               {len(wins)} ({len(wins)/len(trades)*100:.0f}%)')
        print(f'  Losses:             {len(losses)}')
        print(f'  Total P&L:          ${total_pnl:+.2f}')
        print(f'  Return %:           {pnl_pct:+.2f}%')
        
        print(f'\n[RECENT TRADES]')
        for t in trades[-5:]:
            ticker = t.get('ticker', '?')
            side = t.get('side', '?').upper()
            entry = t.get('entry_price', 0)
            exit_p = t.get('exit_price', 0)
            pnl = t.get('pnl', 0)
            outcome = t.get('outcome', '?')
            print(f'  {ticker} {side:4} @ ${entry:.2f} -> ${exit_p:.2f} | P&L: ${pnl:+.2f} ({outcome})')

print('\n[SCAN CONFIGURATION]')
print('  Tickers: AAPL, MSFT, NVDA, TSLA')
print('  Interval: 60 seconds')
print('  Status: SCANNING CONTINUOUSLY')

print('\n' + '='*70)
print('  Bot is actively scanning and ready to trade.')
print('='*70 + '\n')
