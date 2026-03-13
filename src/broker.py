"""
Trading Bot - Alpaca Broker Connection
========================================
Handles all communication with your brokerage account via Alpaca's API.

Features:
  - Paper trading (simulated) and live trading modes
  - Place market, limit, and stop orders
  - Automatic stop loss & take profit attachment
  - Position tracking and portfolio summary
  - Order history and trade logging
  - Market hours check (never trade when market is closed)
  - Daily loss limit enforcement (kills trading if you're down too much)

Setup:
  pip install alpaca-trade-api

Get your free Alpaca account + API keys:
  1. Go to https://alpaca.markets
  2. Sign up (free)
  3. Go to Paper Trading → API Keys → Generate
  4. Set the environment variables in .env

⚠️  START WITH PAPER TRADING. Never touch LIVE_TRADING = True
    until the bot has been profitable on paper for at least 30 days.
"""

import os
import logging
from datetime import datetime, time as dtime
from dataclasses import dataclass, field
from typing import Optional
import alpaca_trade_api as tradeapi
from alpaca_trade_api.rest import APIError

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

ALPACA_API_KEY    = os.getenv("ALPACA_API_KEY",    "your_alpaca_key_here")
ALPACA_API_SECRET = os.getenv("ALPACA_API_SECRET", "your_alpaca_secret_here")

# ⚠️  ALWAYS start on paper. Change to False only when ready for real money.
LIVE_TRADING = os.getenv("LIVE_TRADING", "false").lower() == "true"

PAPER_BASE_URL = "https://paper-api.alpaca.markets"
LIVE_BASE_URL  = "https://api.alpaca.markets"

BASE_URL = LIVE_BASE_URL if LIVE_TRADING else PAPER_BASE_URL

# ── Risk settings (edit these to match your risk tolerance) ──
MAX_POSITION_SIZE_PCT  = 0.10   # Max 10% of portfolio in any single trade
MAX_DAILY_LOSS_PCT     = 0.03   # Stop ALL trading if down 3% on the day
DEFAULT_STOP_LOSS_PCT  = 0.02   # Auto stop loss at 2% below entry
DEFAULT_TAKE_PROFIT_PCT = 0.04  # Auto take profit at 4% above entry (2:1 RR)
MAX_OPEN_POSITIONS     = 5      # Never hold more than 5 positions at once

# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/trades.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("broker")


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class TradeOrder:
    """Represents a single trade order."""
    ticker: str
    side: str               # buy / sell
    qty: float
    order_type: str         # market / limit / stop
    limit_price: Optional[float] = None
    stop_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    reason: str = ""        # why the bot placed this trade
    order_id: Optional[str] = None
    status: str = "pending"
    filled_price: Optional[float] = None
    filled_at: Optional[datetime] = None


@dataclass
class Position:
    """A currently held position."""
    ticker: str
    qty: float
    avg_entry_price: float
    current_price: float
    market_value: float
    unrealized_pl: float
    unrealized_pl_pct: float
    side: str               # long / short


@dataclass
class Portfolio:
    """Full account snapshot."""
    equity: float           # total account value
    cash: float             # available buying power
    buying_power: float
    daily_pl: float         # profit/loss today
    daily_pl_pct: float
    positions: list = field(default_factory=list)
    total_positions: int = 0
    is_pattern_day_trader: bool = False


# ─────────────────────────────────────────────
# BROKER CLASS
# ─────────────────────────────────────────────

class AlpacaBroker:
    """
    Handles all broker operations.
    All methods are safe — they check market hours, daily loss limits,
    and position limits before ever touching your account.
    """

    def __init__(self):
        if ALPACA_API_KEY == "your_alpaca_key_here":
            raise ValueError(
                "Alpaca API keys not set!\n"
                "Set environment variables:\n"
                "  export ALPACA_API_KEY='your_key'\n"
                "  export ALPACA_API_SECRET='your_secret'"
            )

        self.api = tradeapi.REST(
            ALPACA_API_KEY,
            ALPACA_API_SECRET,
            BASE_URL,
            api_version="v2"
        )

        mode = "[LIVE]" if LIVE_TRADING else "[PAPER]"
        log.info(f"[Broker] Connected to Alpaca - {mode} trading mode")
        log.info(f"[Broker] Risk settings: max position {MAX_POSITION_SIZE_PCT*100}%, "
                 f"daily loss limit {MAX_DAILY_LOSS_PCT*100}%")

        # Track daily starting equity for loss limit
        self._daily_start_equity: Optional[float] = None
        self._trading_halted: bool = False
        self._halt_reason: str = ""


    # ─────────────────────────────────────────
    # ACCOUNT & PORTFOLIO
    # ─────────────────────────────────────────

    def get_portfolio(self) -> Portfolio:
        """Fetch full account snapshot including all open positions."""
        try:
            account   = self.api.get_account()
            positions = self.api.list_positions()

            equity       = float(account.equity)
            cash         = float(account.cash)
            buying_power = float(account.buying_power)
            daily_pl     = float(account.equity) - float(account.last_equity)
            daily_pl_pct = round(daily_pl / float(account.last_equity) * 100, 2) \
                           if float(account.last_equity) > 0 else 0.0

            # Set daily start equity (first call of the day)
            if self._daily_start_equity is None:
                self._daily_start_equity = float(account.last_equity)

            pos_list = []
            for p in positions:
                pos_list.append(Position(
                    ticker=p.symbol,
                    qty=float(p.qty),
                    avg_entry_price=float(p.avg_entry_price),
                    current_price=float(p.current_price),
                    market_value=float(p.market_value),
                    unrealized_pl=float(p.unrealized_pl),
                    unrealized_pl_pct=float(p.unrealized_plpc) * 100,
                    side=p.side
                ))

            portfolio = Portfolio(
                equity=equity,
                cash=cash,
                buying_power=buying_power,
                daily_pl=daily_pl,
                daily_pl_pct=daily_pl_pct,
                positions=pos_list,
                total_positions=len(pos_list),
                is_pattern_day_trader=account.pattern_day_trader
            )

            return portfolio

        except APIError as e:
            log.error(f"[Broker] Failed to fetch portfolio: {e}")
            raise


    # ─────────────────────────────────────────
    # MARKET HOURS
    # ─────────────────────────────────────────

    def is_market_open(self) -> bool:
        """Check if the US stock market is currently open."""
        try:
            clock = self.api.get_clock()
            return clock.is_open
        except Exception as e:
            log.error(f"[Broker] Clock check failed: {e}")
            return False

    def get_market_hours(self) -> dict:
        """Return today's market open/close times."""
        try:
            clock = self.api.get_clock()
            return {
                "is_open":    clock.is_open,
                "next_open":  str(clock.next_open),
                "next_close": str(clock.next_close),
            }
        except Exception as e:
            log.error(f"[Broker] Failed to get market hours: {e}")
            return {}


    # ─────────────────────────────────────────
    # SAFETY CHECKS
    # ─────────────────────────────────────────

    def _check_safety(self, portfolio: Portfolio) -> tuple:
        """
        Run all safety checks before placing any order.
        Returns (safe_to_trade, reason_if_not).
        """
        # 1. Market must be open
        if not self.is_market_open():
            return False, "Market is closed"

        # 2. Daily loss limit
        if self._daily_start_equity:
            daily_loss_pct = (portfolio.equity - self._daily_start_equity) / self._daily_start_equity
            if daily_loss_pct <= -MAX_DAILY_LOSS_PCT:
                self._trading_halted = True
                self._halt_reason = f"Daily loss limit hit ({daily_loss_pct*100:.1f}%)"
                log.warning(f"[Broker] 🛑 {self._halt_reason} — halting all trading")
                return False, self._halt_reason

        # 3. Manual halt
        if self._trading_halted:
            return False, f"Trading halted: {self._halt_reason}"

        # 4. Max open positions
        if portfolio.total_positions >= MAX_OPEN_POSITIONS:
            return False, f"Max positions reached ({MAX_OPEN_POSITIONS})"

        return True, ""

    def _calculate_position_size(self, portfolio: Portfolio, price: float) -> float:
        """
        Calculate how many shares to buy based on portfolio size and risk settings.
        Never risks more than MAX_POSITION_SIZE_PCT of total equity per trade.
        """
        max_dollar_amount = portfolio.equity * MAX_POSITION_SIZE_PCT
        # Also cap at available cash
        dollar_amount = min(max_dollar_amount, portfolio.cash * 0.95)
        shares = dollar_amount / price
        return round(shares, 2)


    # ─────────────────────────────────────────
    # ORDER PLACEMENT
    # ─────────────────────────────────────────

    def place_order(self, order: TradeOrder) -> TradeOrder:
        """
        Place an order with automatic stop loss and take profit.

        This is the ONLY function that touches your account.
        All other functions call this one.
        """
        portfolio = self.get_portfolio()
        safe, reason = self._check_safety(portfolio)

        if not safe:
            log.warning(f"[Broker] Order blocked: {reason}")
            order.status = "blocked"
            order.reason = reason
            return order

        try:
            log.info(f"[Broker] Placing {order.side.upper()} order: "
                     f"{order.qty} shares of {order.ticker} "
                     f"({'market' if order.order_type == 'market' else f'limit @${order.limit_price}'})")
            log.info(f"[Broker] Reason: {order.reason}")

            # Build order kwargs
            kwargs = dict(
                symbol      = order.ticker,
                qty         = order.qty,
                side        = order.side,
                type        = order.order_type,
                time_in_force = "day",
            )

            if order.order_type == "limit" and order.limit_price:
                kwargs["limit_price"] = str(round(order.limit_price, 2))

            # Attach bracket (stop loss + take profit) for buy orders
            if order.side == "buy" and order.stop_loss and order.take_profit:
                kwargs["order_class"]  = "bracket"
                kwargs["stop_loss"]    = {"stop_price": str(round(order.stop_loss, 2))}
                kwargs["take_profit"]  = {"limit_price": str(round(order.take_profit, 2))}
                log.info(f"[Broker] Bracket: SL=${order.stop_loss:.2f}, TP=${order.take_profit:.2f}")

            result = self.api.submit_order(**kwargs)

            order.order_id = result.id
            order.status   = result.status
            log.info(f"[Broker] ✅ Order submitted: {result.id} [{result.status}]")

            return order

        except APIError as e:
            log.error(f"[Broker] ❌ Order failed: {e}")
            order.status = "failed"
            return order


    def buy(self, ticker: str, reason: str = "",
            order_type: str = "market",
            limit_price: Optional[float] = None,
            custom_stop_loss_pct: Optional[float] = None,
            custom_take_profit_pct: Optional[float] = None) -> TradeOrder:
        """
        Buy a stock. Auto-calculates position size, stop loss, and take profit.

        Args:
            ticker:    Stock symbol e.g. "AAPL"
            reason:    Why the bot is buying (logged for analysis)
            order_type: "market" or "limit"
            limit_price: Required if order_type="limit"
            custom_stop_loss_pct: Override default stop loss %
            custom_take_profit_pct: Override default take profit %
        """
        portfolio = self.get_portfolio()

        # Get current price
        try:
            quote = self.api.get_latest_trade(ticker)
            price = float(quote.price)
        except Exception:
            if limit_price:
                price = limit_price
            else:
                log.error(f"[Broker] Could not get price for {ticker}")
                return TradeOrder(ticker=ticker, side="buy", qty=0,
                                  order_type=order_type, status="failed",
                                  reason="Could not fetch price")

        qty = self._calculate_position_size(portfolio, price)
        if qty < 1:
            log.warning(f"[Broker] Insufficient funds to buy even 1 share of {ticker} at ${price}")
            return TradeOrder(ticker=ticker, side="buy", qty=0,
                              order_type=order_type, status="blocked",
                              reason="Insufficient funds")

        sl_pct = custom_stop_loss_pct   or DEFAULT_STOP_LOSS_PCT
        tp_pct = custom_take_profit_pct or DEFAULT_TAKE_PROFIT_PCT

        stop_loss   = round(price * (1 - sl_pct), 2)
        take_profit = round(price * (1 + tp_pct), 2)

        order = TradeOrder(
            ticker=ticker,
            side="buy",
            qty=qty,
            order_type=order_type,
            limit_price=limit_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reason=reason
        )

        return self.place_order(order)


    def sell(self, ticker: str, reason: str = "",
             qty: Optional[float] = None) -> TradeOrder:
        """
        Sell a position. If qty is None, sells the entire position.
        """
        # Check if we actually hold this stock
        try:
            position = self.api.get_position(ticker)
            held_qty = float(position.qty)
        except APIError:
            log.warning(f"[Broker] No position found for {ticker} — cannot sell")
            return TradeOrder(ticker=ticker, side="sell", qty=0,
                              order_type="market", status="blocked",
                              reason="No position to sell")

        sell_qty = qty or held_qty

        order = TradeOrder(
            ticker=ticker,
            side="sell",
            qty=sell_qty,
            order_type="market",
            reason=reason
        )

        return self.place_order(order)


    def close_position(self, ticker: str, reason: str = "Manual close") -> TradeOrder:
        """Close an entire position immediately at market price."""
        return self.sell(ticker, reason=reason)


    def close_all_positions(self, reason: str = "Emergency close all") -> list:
        """
        Close ALL open positions immediately.
        Use this for emergency exits or end-of-day cleanup.
        """
        log.warning(f"[Broker] 🚨 Closing ALL positions — {reason}")
        results = []
        try:
            positions = self.api.list_positions()
            for p in positions:
                result = self.close_position(p.symbol, reason=reason)
                results.append(result)
            log.info(f"[Broker] Closed {len(results)} positions")
        except Exception as e:
            log.error(f"[Broker] Error closing positions: {e}")
        return results


    def cancel_all_orders(self) -> bool:
        """Cancel all pending open orders."""
        try:
            self.api.cancel_all_orders()
            log.info("[Broker] All pending orders cancelled")
            return True
        except Exception as e:
            log.error(f"[Broker] Error cancelling orders: {e}")
            return False


    # ─────────────────────────────────────────
    # POSITION MANAGEMENT
    # ─────────────────────────────────────────

    def get_position(self, ticker: str) -> Optional[Position]:
        """Get a single position by ticker. Returns None if not held."""
        try:
            p = self.api.get_position(ticker)
            return Position(
                ticker=p.symbol,
                qty=float(p.qty),
                avg_entry_price=float(p.avg_entry_price),
                current_price=float(p.current_price),
                market_value=float(p.market_value),
                unrealized_pl=float(p.unrealized_pl),
                unrealized_pl_pct=float(p.unrealized_plpc) * 100,
                side=p.side
            )
        except APIError:
            return None


    def check_stop_loss(self, ticker: str, current_price: float,
                        custom_stop_pct: Optional[float] = None) -> bool:
        """
        Manually check if a position has hit its stop loss.
        Returns True if stop loss triggered (position should be closed).

        Note: Bracket orders handle SL automatically, but this is a
        manual safety net for market orders or if the bracket fails.
        """
        position = self.get_position(ticker)
        if not position:
            return False

        sl_pct     = custom_stop_pct or DEFAULT_STOP_LOSS_PCT
        stop_price = position.avg_entry_price * (1 - sl_pct)

        if current_price <= stop_price:
            log.warning(f"[Broker] ⚠️  Stop loss triggered for {ticker}: "
                        f"entry=${position.avg_entry_price:.2f}, "
                        f"current=${current_price:.2f}, "
                        f"stop=${stop_price:.2f}")
            return True
        return False


    # ─────────────────────────────────────────
    # ORDER HISTORY & LOGGING
    # ─────────────────────────────────────────

    def get_recent_orders(self, limit: int = 20) -> list:
        """Fetch recent order history."""
        try:
            orders = self.api.list_orders(status="all", limit=limit)
            return [{
                "id":         o.id,
                "ticker":     o.symbol,
                "side":       o.side,
                "qty":        o.qty,
                "type":       o.order_type,
                "status":     o.status,
                "filled_at":  str(o.filled_at),
                "filled_price": str(o.filled_avg_price),
            } for o in orders]
        except Exception as e:
            log.error(f"[Broker] Error fetching orders: {e}")
            return []


    def print_portfolio_summary(self):
        """Print a clean portfolio summary to the console."""
        p = self.get_portfolio()
        mode = "🔴 LIVE" if LIVE_TRADING else "🟡 PAPER"

        print(f"\n{'='*50}")
        print(f"  PORTFOLIO SUMMARY  {mode}")
        print(f"{'='*50}")
        print(f"  Equity:       ${p.equity:,.2f}")
        print(f"  Cash:         ${p.cash:,.2f}")
        print(f"  Buying Power: ${p.buying_power:,.2f}")
        print(f"  Daily P/L:    ${p.daily_pl:+,.2f} ({p.daily_pl_pct:+.2f}%)")
        print(f"  Positions:    {p.total_positions}/{MAX_OPEN_POSITIONS}")
        print(f"{'─'*50}")

        if p.positions:
            for pos in p.positions:
                emoji = "🟢" if pos.unrealized_pl >= 0 else "🔴"
                print(f"  {emoji} {pos.ticker:<6} "
                      f"qty={pos.qty:<6} "
                      f"entry=${pos.avg_entry_price:<8.2f} "
                      f"now=${pos.current_price:<8.2f} "
                      f"P/L=${pos.unrealized_pl:+.2f} ({pos.unrealized_pl_pct:+.1f}%)")
        else:
            print("  No open positions")

        print(f"{'='*50}\n")

        if self._trading_halted:
            print(f"  ⛔ TRADING HALTED: {self._halt_reason}")

    def halt_trading(self, reason: str):
        """Manually halt all trading (emergency stop)."""
        self._trading_halted = True
        self._halt_reason = reason
        log.warning(f"[Broker] 🛑 Trading manually halted: {reason}")

    def resume_trading(self):
        """Resume trading after a manual halt."""
        self._trading_halted = False
        self._halt_reason = ""
        log.info("[Broker] ✅ Trading resumed")


# ─────────────────────────────────────────────
# RUN — test the connection
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "="*50)
    print("  ALPACA BROKER CONNECTION TEST")
    print("="*50)

    # Check keys are set
    if ALPACA_API_KEY == "your_alpaca_key_here":
        print("\n⚠️  API keys not set yet.")
        print("Get free paper trading keys at https://alpaca.markets")
        print("\nThen set them in .env:")
        print("  ALPACA_API_KEY='your_key'")
        print("  ALPACA_API_SECRET='your_secret'")
        print("\nThen re-run this script.\n")
        exit(0)

    try:
        broker = AlpacaBroker()

        # Show portfolio
        broker.print_portfolio_summary()

        # Show market hours
        hours = broker.get_market_hours()
        print(f"Market open:  {hours.get('is_open')}")
        print(f"Next open:    {hours.get('next_open')}")
        print(f"Next close:   {hours.get('next_close')}")

        # Show recent orders
        orders = broker.get_recent_orders(limit=5)
        if orders:
            print(f"\nLast {len(orders)} orders:")
            for o in orders:
                print(f"  {o['side'].upper()} {o['ticker']} x{o['qty']} "
                      f"@ ${o['filled_price']} [{o['status']}]")

        print("\n✅ Broker connection working — ready for signal engine.")

    except Exception as e:
        print(f"\n❌ Broker connection failed: {e}")
        exit(1)
