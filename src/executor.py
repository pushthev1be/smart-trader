"""
Trading Executor - Bridges signal engine to Alpaca broker

Handles:
  - Signal → Order flow
  - Risk management validation
  - Position tracking
  - Emergency stops
"""

from typing import Optional
from src.data_pipeline import MarketSnapshot, get_market_snapshot, snapshot_to_dict
from src.signals import generate_trade_signal, TradeSignal
from src.scrapers import run_all_scrapers, result_to_dict
from src.broker import AlpacaBroker, TradeOrder
from src.risk_manager import RiskManager, RiskCheck
import logging

log = logging.getLogger("executor")


class TradingExecutor:
    """
    Main execution engine.
    Takes market snapshots → generates signals → places orders.
    """

    def __init__(self, enable_live_trading: bool = False, starting_equity: float = 100_000):
        """
        Initialize executor with broker connection and risk manager.
        
        Args:
            enable_live_trading: If True, will place REAL trades.
                                If False, only simulates (dry run).
            starting_equity: Initial account equity for risk sizing.
        """
        try:
            self.broker = AlpacaBroker()
            self.live_mode = enable_live_trading
            self.risk_manager = RiskManager(starting_equity=starting_equity)
            mode = "[LIVE]" if self.live_mode else "[PAPER]"
            log.info(f"[Executor] Initialized in {mode} mode")
        except ValueError as e:
            log.error(f"[Executor] Broker initialization failed: {e}")
            raise

    def analyze_and_trade(self, ticker: str, company_name: str = "") -> dict:
        """
        Full pipeline: fetch data → generate signal → execute trade.
        
        Args:
            ticker: Stock symbol (e.g., "AAPL")
            company_name: Optional company name for news sentiment (e.g., "Apple")
            
        Returns:
            Dict with snapshot, signal, and execution result
        """
        log.info(f"\n[Executor] === Analyzing {ticker} ===")

        # 1. Get market data
        try:
            snapshot = get_market_snapshot(ticker, company_name=company_name)
        except Exception as e:
            log.error(f"[Executor] Failed to fetch snapshot: {e}")
            return {"error": str(e)}

        # 2. Check safety overrides (earnings, econ events)
        if snapshot.skip_reason:
            log.warning(f"[Executor] ⛔ Skipping {ticker}: {snapshot.skip_reason}")
            return {
                "ticker": ticker,
                "snapshot": snapshot,
                "signal": None,
                "action": "HOLD",
                "reason": snapshot.skip_reason,
            }

        # 3. Generate trading signal
        try:
            # Convert snapshot to dict for new signal engine
            snapshot_dict = snapshot_to_dict(snapshot)
            
            # Try to get scraper results for sentiment/news data
            try:
                scraper_result = run_all_scrapers(ticker, company_name=company_name)
                scraper_dict = result_to_dict(scraper_result) if scraper_result else None
            except:
                scraper_dict = None
            
            signal = generate_trade_signal(snapshot_dict, scraper_dict)
        except Exception as e:
            log.error(f"[Executor] Signal generation failed: {e}")
            return {"error": str(e)}

        log.info(f"[Executor] Signal: {signal.action} (confidence: {signal.confidence:.1%})")

        # 4. Execute trade if signal is strong enough
        result = self._execute_signal(ticker, snapshot, signal)

        return {
            "ticker": ticker,
            "snapshot": snapshot,
            "signal": signal,
            "execution": result,
        }

    def _execute_signal(self, ticker: str, snapshot, signal: TradeSignal) -> Optional[TradeOrder]:
        """
        Convert signal into broker order.
        Only executes if confidence is high enough AND risk checks pass.
        """
        portfolio = self.broker.get_portfolio()

        # Confidence threshold for actual execution
        MIN_CONFIDENCE = 0.60

        if signal.action == "HOLD":
            log.info(f"[Executor] HOLD signal — taking no action")
            return None

        if signal.confidence < MIN_CONFIDENCE:
            log.info(
                f"[Executor] {signal.action} signal too weak "
                f"({signal.confidence:.1%} < {MIN_CONFIDENCE:.0%}) — skipping"
            )
            return None

        # ── RUN PRE-TRADE RISK CHECK ──
        open_tickers = [p.ticker for p in portfolio.positions]
        risk_check = self.risk_manager.check_trade(
            ticker=ticker,
            side="buy" if signal.action == "BUY" else "sell",
            entry_price=signal.entry_price,
            equity=portfolio.equity,
            signal_confidence=signal.confidence,
            open_positions=open_tickers,
            stop_loss_price=signal.stop_loss,
            take_profit_price=signal.take_profit,
        )

        if not risk_check.approved:
            log.warning(f"[Executor] ❌ Risk check failed: {risk_check.reason}")
            return None

        if risk_check.warnings:
            for warning in risk_check.warnings:
                log.warning(f"[Executor] ⚠️  {warning}")

        # ─── BUY ───
        if signal.action == "BUY":
            log.info(f"[Executor] 🟢 BUY signal (confidence: {signal.confidence:.1%})")
            log.info(f"[Executor] Entry: ${signal.entry_price:.2f}")
            log.info(f"[Executor] Stop Loss: ${risk_check.stop_loss:.2f} (risk ${risk_check.risk_amount:.2f})")
            log.info(f"[Executor] Take Profit: ${risk_check.take_profit:.2f}")
            log.info(f"[Executor] Qty: {risk_check.qty} shares (${risk_check.position_size_usd:,.2f})")
            log.info(f"[Executor] Risk/Reward: {signal.risk_reward_ratio:.2f}:1")

            # Check if we already hold this
            position = self.broker.get_position(ticker)
            if position:
                log.warning(f"[Executor] Already holding {ticker} — skipping")
                return None

            # Execute if live trading enabled
            if self.live_mode:
                log.warning(f"[Executor] [LIVE_BUY] Executing live buy order")
                order = self.broker.buy(
                    ticker,
                    qty=risk_check.qty,
                    reason=" | ".join(signal.reasoning),
                    custom_stop_loss_pct=None,  # Use risk manager's SL
                    custom_take_profit_pct=None,
                )
                log.info(f"[Executor] Order: {order.order_id} [{order.status}]")
                # Record in trade journal
                if order.filled_price:
                    self.risk_manager.record_trade_open(
                        ticker=ticker,
                        side="buy",
                        entry_price=order.filled_price,
                        qty=risk_check.qty,
                        stop_loss=risk_check.stop_loss,
                        take_profit=risk_check.take_profit,
                        risk_amount=risk_check.risk_amount,
                        risk_pct=risk_check.risk_pct,
                        signal_confidence=signal.confidence,
                        notes=" | ".join(signal.reasoning[:2]),
                    )
                return order
            else:
                log.info(f"[Executor] [DRY_RUN] Would place BUY {risk_check.qty} shares @ ${signal.entry_price:.2f}")
                return None

        # ─── SELL ───
        elif signal.action == "SELL":
            log.info(f"[Executor] [SELL] Signal detected (confidence: {signal.confidence:.1%})")

            position = self.broker.get_position(ticker)
            if not position:
                log.warning(f"[Executor] Not holding {ticker} — cannot sell")
                return None

            log.info(f"[Executor] Current position: {position.qty} shares @ ${position.avg_entry_price:.2f}")
            log.info(f"[Executor] Current price: ${position.current_price:.2f}")
            log.info(f"[Executor] Unrealized P/L: ${position.unrealized_pl:.2f} "
                     f"({position.unrealized_pl_pct:+.1f}%)")

            # Execute if live trading enabled
            if self.live_mode:
                log.warning(f"[Executor] [LIVE_SELL] Executing live sell order")
                order = self.broker.sell(
                    ticker,
                    reason=" | ".join(signal.reasoning),
                )
                log.info(f"[Executor] Order: {order.order_id} [{order.status}]")
                # Record in trade journal
                if order.filled_price:
                    self.risk_manager.record_trade_close(
                        trade_id=f"{ticker}_*",  # Find by ticker
                        exit_price=order.filled_price,
                        exit_reason="signal",
                    )
                return order
            else:
                log.info(f"[Executor] [DRY_RUN] Would place SELL order (live trading disabled)")
                return None

        return None

    def monitor_positions(self) -> dict:
        """
        Check all open positions and their status.
        Returns summary of P/L, at-risk positions, etc.
        """
        portfolio = self.broker.get_portfolio()
        
        log.info(f"\n[Executor] === Position Monitor ===")
        log.info(f"Equity: ${portfolio.equity:,.2f}")
        log.info(f"Daily P/L: ${portfolio.daily_pl:+,.2f} ({portfolio.daily_pl_pct:+.2f}%)")
        log.info(f"Open positions: {portfolio.total_positions}")

        at_risk = []
        for pos in portfolio.positions:
            status = "🟢 UP" if pos.unrealized_pl >= 0 else "🔴 DOWN"
            log.info(
                f"  {status} {pos.ticker}: "
                f"{pos.qty} shares @ ${pos.avg_entry_price:.2f}, "
                f"now ${pos.current_price:.2f}, "
                f"P/L ${pos.unrealized_pl:+.2f}"
            )

            # Flag positions down > 2% (default stop loss)
            if pos.unrealized_pl_pct < -2.0:
                at_risk.append({
                    "ticker": pos.ticker,
                    "loss_pct": pos.unrealized_pl_pct,
                    "reason": "Below 2% stop loss",
                })

        if at_risk:
            log.warning(f"[Executor] ⚠️  {len(at_risk)} position(s) at risk:")
            for risk in at_risk:
                log.warning(f"  {risk['ticker']}: {risk['loss_pct']:.1f}% ({risk['reason']})")

        return {
            "portfolio": portfolio,
            "at_risk_positions": at_risk,
        }

    def emergency_close_all(self, reason: str = "Manual emergency close"):
        """
        Immediately close all positions. Use in emergencies only.
        """
        log.error(f"[Executor] 🚨 EMERGENCY CLOSE ALL: {reason}")
        if self.live_mode:
            self.broker.close_all_positions(reason=reason)
        else:
            log.info("[Executor] DRY RUN: Would close all positions")

    def halt_trading(self, reason: str):
        """Halt all future trading (manual kill switch)."""
        self.broker.halt_trading(reason)
        log.warning(f"[Executor] 🛑 Trading halted: {reason}")

    def resume_trading(self):
        """Resume trading after a halt."""
        self.broker.resume_trading()
        log.info("[Executor] ✅ Trading resumed")


if __name__ == "__main__":
    # Example usage
    import sys

    # Check if live mode was requested
    live_mode = "--live" in sys.argv

    if live_mode:
        print("\n⚠️  WARNING: Running in LIVE trading mode!")
        print("   This will place REAL trades with REAL money.")
        print("   Press Ctrl+C to cancel in the next 5 seconds...")
        import time
        try:
            time.sleep(5)
        except KeyboardInterrupt:
            print("Cancelled!")
            exit(0)

    # Initialize executor
    executor = TradingExecutor(enable_live_trading=live_mode)

    # Analyze and trade a few tickers
    tickers = ["AAPL", "MSFT"]
    for ticker in tickers:
        result = executor.analyze_and_trade(ticker)
        if "error" not in result:
            print(f"\n{ticker} Signal: {result['signal'].action if result['signal'] else 'None'}")

    # Show position summary
    inventory = executor.monitor_positions()
    print(f"\nPositions: {len(inventory['portfolio'].positions)}")
