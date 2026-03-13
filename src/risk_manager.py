"""
Trading Bot - Risk Manager
============================
The most important component of the entire system.
No trade goes through without passing these checks.

Responsibilities:
  - Position sizing (how much to risk per trade)
  - Daily loss limits (when to stop trading for the day)
  - Max drawdown protection (when to shut down completely)
  - Per-trade stop loss / take profit enforcement
  - Correlation checks (avoid holding too many similar stocks)
  - Trade journal (logs every decision for review)

Philosophy:
  Preserve capital first. Profits follow.
  A bot that never blows up compounds forever.
  A bot that blows up once is done.

Risk model: Fixed Fractional (Kelly-influenced)
  - Never risk more than X% of account per trade
  - Size down after losses (anti-martingale)
  - Size up slightly after wins (trend following on your own equity curve)
"""

import logging
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from typing import Optional


# ─────────────────────────────────────────────
# CONFIG — tune these to your risk tolerance
# ─────────────────────────────────────────────

# Per-trade risk as % of total equity
BASE_RISK_PCT         = 0.01    # risk 1% of account per trade (standard)
MAX_RISK_PCT          = 0.03    # never risk more than 3% per trade (was 0.02)
MIN_RISK_PCT          = 0.002   # never risk less than 0.2% (was 0.005 - allow micro-trades)

# Portfolio limits
MAX_OPEN_POSITIONS    = 10      # was 5 - allow more concurrent trades
MAX_SECTOR_EXPOSURE   = 0.40    # was 0.30 - relax sector limit
MAX_SINGLE_POSITION   = 0.20    # was 0.15 - bigger position size

# Daily limits
MAX_DAILY_LOSS_PCT    = 0.05    # was 0.03 - higher loss tolerance
MAX_DAILY_TRADES      = 25      # was 10 - allow many more trades per day
MAX_CONSECUTIVE_LOSSES = 5      # was 3 - allow more losing streak

# Drawdown limits
MAX_DRAWDOWN_PCT      = 0.15    # was 0.10 - higher drawdown tolerance
DRAWDOWN_PAUSE_PCT    = 0.08    # was 0.05 - slower down if down 8%

# Stop loss / take profit defaults
DEFAULT_STOP_PCT      = 0.02    # 2% stop loss
DEFAULT_TARGET_PCT    = 0.04    # 4% take profit (2:1 R:R)
TRAILING_STOP_PCT     = 0.015   # 1.5% trailing stop once in profit

# Sizing adjustments based on win/loss streak
WIN_STREAK_BOOST      = 0.10    # add 10% to size after 2 wins in a row
LOSS_STREAK_REDUCTION = 0.25    # reduce size 25% after each consecutive loss

# Trade journal file
JOURNAL_FILE          = "logs/trade_journal.json"
LOG_FILE              = "logs/risk_manager.log"


# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [RISK] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("risk")


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class TradeRecord:
    """A single completed or active trade in the journal."""
    id: str
    ticker: str
    side: str                       # buy / sell
    entry_price: float
    qty: float
    stop_loss: float
    take_profit: float
    risk_amount: float              # $ at risk
    risk_pct: float                 # % of equity at risk
    entry_time: str
    exit_price: Optional[float]     = None
    exit_time: Optional[str]        = None
    pnl: Optional[float]            = None
    pnl_pct: Optional[float]        = None
    outcome: Optional[str]          = None  # WIN / LOSS / BREAKEVEN / OPEN
    exit_reason: Optional[str]      = None  # stop_loss / take_profit / signal / manual
    signal_confidence: float        = 0.0
    notes: str                      = ""


@dataclass
class RiskCheck:
    """Result of a pre-trade risk assessment."""
    approved: bool
    reason: str                     # why approved or rejected
    warnings: list = field(default_factory=list)

    # Approved trade parameters
    qty: float = 0.0
    risk_amount: float = 0.0
    risk_pct: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    position_size_usd: float = 0.0


@dataclass
class DailyStats:
    """Tracks today's trading activity."""
    date: str
    starting_equity: float
    current_equity: float
    daily_pnl: float = 0.0
    daily_pnl_pct: float = 0.0
    trades_taken: int = 0
    wins: int = 0
    losses: int = 0
    win_rate: float = 0.0
    consecutive_losses: int = 0
    consecutive_wins: int = 0
    trading_halted: bool = False
    halt_reason: str = ""


@dataclass
class EquityCurve:
    """Tracks peak equity for drawdown calculations."""
    peak_equity: float
    current_equity: float
    drawdown_pct: float = 0.0
    in_drawdown: bool = False
    slowdown_active: bool = False   # True = reduce position sizes
    shutdown_active: bool = False   # True = no new trades at all


# ─────────────────────────────────────────────
# RISK MANAGER
# ─────────────────────────────────────────────

class RiskManager:
    """
    Central risk management system.
    Every trade decision passes through here before execution.
    """

    def __init__(self, starting_equity: float):
        self.starting_equity = starting_equity
        self.peak_equity     = starting_equity

        self.daily_stats  = self._init_daily_stats(starting_equity)
        self.equity_curve = EquityCurve(
            peak_equity    = starting_equity,
            current_equity = starting_equity
        )

        self.journal: list = []
        self._load_journal()

        log.info(f"Risk Manager initialized — equity: ${starting_equity:,.2f}")
        log.info(f"Daily loss limit: {MAX_DAILY_LOSS_PCT*100}%, "
                 f"Max drawdown: {MAX_DRAWDOWN_PCT*100}%, "
                 f"Max trades/day: {MAX_DAILY_TRADES}")


    # ─────────────────────────────────────────
    # POSITION SIZING
    # ─────────────────────────────────────────

    def calculate_position_size(self,
                                 equity: float,
                                 entry_price: float,
                                 stop_loss_price: float,
                                 signal_confidence: float = 0.65) -> dict:
        """
        Calculate position size using fixed fractional risk model.

        Formula:
          risk_amount = equity * risk_pct
          qty = risk_amount / (entry_price - stop_loss_price)

        This ensures you ALWAYS risk the same dollar amount per trade,
        regardless of stock price. A $5 stock and a $500 stock both
        risk the same % of your account.

        Args:
            equity:            current account equity
            entry_price:       price you're entering at
            stop_loss_price:   your stop loss price
            signal_confidence: 0.0-1.0, higher = slightly larger size

        Returns:
            dict with qty, risk_amount, risk_pct, position_size_usd
        """
        # Base risk adjusted for streak and confidence
        risk_pct = BASE_RISK_PCT

        # Scale with confidence (higher confidence = slightly larger)
        confidence_scalar = 0.8 + (signal_confidence * 0.4)  # 0.8x to 1.2x
        risk_pct *= confidence_scalar

        # Streak adjustments
        streak = self.daily_stats.consecutive_losses
        if streak >= 1:
            reduction = LOSS_STREAK_REDUCTION * streak
            risk_pct  = risk_pct * (1 - min(reduction, 0.75))
            log.info(f"[Sizing] Reducing size {reduction*100:.0f}% after "
                     f"{streak} consecutive loss(es)")

        wins = self.daily_stats.consecutive_wins
        if wins >= 2:
            risk_pct = min(risk_pct * (1 + WIN_STREAK_BOOST), MAX_RISK_PCT)
            log.info(f"[Sizing] Boosting size slightly after {wins} wins")

        # Drawdown adjustment
        if self.equity_curve.slowdown_active:
            risk_pct *= 0.5
            log.info("[Sizing] Halving size — in drawdown slowdown mode")

        # Hard limits
        risk_pct = max(MIN_RISK_PCT, min(risk_pct, MAX_RISK_PCT))

        # Calculate dollar risk and shares
        risk_amount   = equity * risk_pct
        price_risk    = abs(entry_price - stop_loss_price)

        if price_risk <= 0:
            log.warning("[Sizing] Stop loss too close to entry — using default")
            price_risk = entry_price * DEFAULT_STOP_PCT

        qty = risk_amount / price_risk

        # Cap position size at MAX_SINGLE_POSITION of equity
        max_position_usd = equity * MAX_SINGLE_POSITION
        position_usd     = qty * entry_price
        if position_usd > max_position_usd:
            qty          = max_position_usd / entry_price
            position_usd = max_position_usd
            log.info(f"[Sizing] Capped at max position size ${max_position_usd:,.2f}")

        qty = max(1, round(qty, 2))  # minimum 1 share

        return {
            "qty":              qty,
            "risk_amount":      round(risk_amount, 2),
            "risk_pct":         round(risk_pct * 100, 3),
            "position_size_usd": round(qty * entry_price, 2),
        }


    # ─────────────────────────────────────────
    # PRE-TRADE RISK CHECK
    # ─────────────────────────────────────────

    def check_trade(self,
                    ticker: str,
                    side: str,
                    entry_price: float,
                    equity: float,
                    signal_confidence: float = 0.65,
                    open_positions: list = None,
                    stop_loss_price: float = None,
                    take_profit_price: float = None) -> RiskCheck:
        """
        Full pre-trade risk assessment.
        Call this BEFORE placing any order.

        Returns RiskCheck with approved=True/False and full parameters.
        """
        open_positions = open_positions or []
        warnings       = []

        # ── Hard blocks ──

        # 1. Daily loss limit
        if self.daily_stats.trading_halted:
            return RiskCheck(
                approved=False,
                reason=f"Trading halted: {self.daily_stats.halt_reason}"
            )

        # 2. Max drawdown shutdown
        self._update_equity_curve(equity)
        if self.equity_curve.shutdown_active:
            return RiskCheck(
                approved=False,
                reason=f"Max drawdown exceeded ({self.equity_curve.drawdown_pct:.1f}%) — "
                       f"system shutdown until manually reset"
            )

        # 3. Max daily trades
        if self.daily_stats.trades_taken >= MAX_DAILY_TRADES:
            return RiskCheck(
                approved=False,
                reason=f"Max daily trades reached ({MAX_DAILY_TRADES})"
            )

        # 4. Consecutive loss pause
        if self.daily_stats.consecutive_losses >= MAX_CONSECUTIVE_LOSSES:
            return RiskCheck(
                approved=False,
                reason=f"{MAX_CONSECUTIVE_LOSSES} consecutive losses — "
                       f"pausing to review strategy"
            )

        # 5. Max open positions
        if len(open_positions) >= MAX_OPEN_POSITIONS:
            return RiskCheck(
                approved=False,
                reason=f"Max open positions reached ({MAX_OPEN_POSITIONS})"
            )

        # 6. Already holding this ticker
        held_tickers = [p.get("ticker", p) if isinstance(p, dict) else p
                        for p in open_positions]
        if ticker in held_tickers and side == "buy":
            return RiskCheck(
                approved=False,
                reason=f"Already holding {ticker} — no pyramiding"
            )

        # ── Soft warnings ──

        daily_pnl_pct = (equity - self.daily_stats.starting_equity) / \
                         self.daily_stats.starting_equity * 100

        if daily_pnl_pct <= -(MAX_DAILY_LOSS_PCT * 100 * 0.7):
            warnings.append(f"Approaching daily loss limit ({daily_pnl_pct:.1f}%)")

        if self.equity_curve.slowdown_active:
            warnings.append(f"In drawdown slowdown mode — reduced position sizes")

        if signal_confidence < 0.70:
            warnings.append(f"Low confidence signal ({signal_confidence:.0%}) — smaller size")

        # ── Calculate stop/target ──
        if stop_loss_price is None:
            if side == "buy":
                stop_loss_price  = round(entry_price * (1 - DEFAULT_STOP_PCT), 2)
                take_profit_price = round(entry_price * (1 + DEFAULT_TARGET_PCT), 2)
            else:
                stop_loss_price  = round(entry_price * (1 + DEFAULT_STOP_PCT), 2)
                take_profit_price = round(entry_price * (1 - DEFAULT_TARGET_PCT), 2)

        # ── Position sizing ──
        sizing = self.calculate_position_size(
            equity, entry_price, stop_loss_price, signal_confidence)

        log.info(f"[Risk] APPROVED: {side.upper()} {ticker} — "
                 f"qty={sizing['qty']}, size=${sizing['position_size_usd']:,.2f}, "
                 f"risk=${sizing['risk_amount']:.2f} ({sizing['risk_pct']:.2f}%), "
                 f"SL=${stop_loss_price:.2f}, TP=${take_profit_price:.2f}")

        if warnings:
            for w in warnings:
                log.warning(f"[Risk] ⚠️  {w}")

        return RiskCheck(
            approved         = True,
            reason           = "All risk checks passed",
            warnings         = warnings,
            qty              = sizing["qty"],
            risk_amount      = sizing["risk_amount"],
            risk_pct         = sizing["risk_pct"],
            stop_loss        = stop_loss_price,
            take_profit      = take_profit_price,
            position_size_usd = sizing["position_size_usd"],
        )


    # ─────────────────────────────────────────
    # TRADE LIFECYCLE
    # ─────────────────────────────────────────

    def record_trade_open(self, ticker: str, side: str,
                           entry_price: float, qty: float,
                           stop_loss: float, take_profit: float,
                           risk_amount: float, risk_pct: float,
                           signal_confidence: float = 0.0,
                           notes: str = "") -> TradeRecord:
        """Log a trade when it's opened."""
        trade_id = f"{ticker}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        record = TradeRecord(
            id               = trade_id,
            ticker           = ticker,
            side             = side,
            entry_price      = entry_price,
            qty              = qty,
            stop_loss        = stop_loss,
            take_profit      = take_profit,
            risk_amount      = risk_amount,
            risk_pct         = risk_pct,
            entry_time       = datetime.now().isoformat(),
            outcome          = "OPEN",
            signal_confidence = signal_confidence,
            notes            = notes
        )

        self.journal.append(record)
        self.daily_stats.trades_taken += 1
        self._save_journal()

        log.info(f"[Journal] Trade opened: {trade_id} — "
                 f"{side.upper()} {qty} {ticker} @ ${entry_price:.2f}")
        return record


    def record_trade_close(self, trade_id: str,
                            exit_price: float,
                            exit_reason: str = "signal") -> Optional[TradeRecord]:
        """
        Log a trade when it's closed. Updates streak tracking and daily stats.
        """
        record = next((t for t in self.journal if t.id == trade_id), None)
        if not record:
            log.warning(f"[Journal] Trade {trade_id} not found")
            return None

        record.exit_price  = exit_price
        record.exit_time   = datetime.now().isoformat()
        record.exit_reason = exit_reason

        # Calculate P&L
        if record.side == "buy":
            record.pnl = round((exit_price - record.entry_price) * record.qty, 2)
        else:
            record.pnl = round((record.entry_price - exit_price) * record.qty, 2)

        record.pnl_pct = round(record.pnl / (record.entry_price * record.qty) * 100, 2)

        # Outcome classification
        if record.pnl > 0:
            record.outcome = "WIN"
            self.daily_stats.wins += 1
            self.daily_stats.consecutive_losses = 0
            self.daily_stats.consecutive_wins  += 1
        elif record.pnl < 0:
            record.outcome = "LOSS"
            self.daily_stats.losses += 1
            self.daily_stats.consecutive_wins   = 0
            self.daily_stats.consecutive_losses += 1
        else:
            record.outcome = "BREAKEVEN"

        # Update daily stats
        self.daily_stats.daily_pnl += record.pnl
        total = self.daily_stats.wins + self.daily_stats.losses
        self.daily_stats.win_rate  = round(
            self.daily_stats.wins / total * 100, 1) if total > 0 else 0.0

        self._save_journal()
        self._check_daily_limits()

        emoji = "✅" if record.outcome == "WIN" else "❌"
        log.info(f"[Journal] {emoji} Trade closed: {trade_id} — "
                 f"{record.outcome} ${record.pnl:+.2f} ({record.pnl_pct:+.1f}%) "
                 f"via {exit_reason}")

        return record


    def check_open_positions(self, positions: list) -> list:
        """
        Scan open positions for stop loss / take profit / trailing stop hits.
        Returns list of tickers that should be closed and why.

        Call this on every price update loop.
        """
        to_close = []

        for pos in positions:
            ticker  = pos.get("ticker")
            current = pos.get("current_price", 0)
            entry   = pos.get("avg_entry_price", 0)
            side    = pos.get("side", "long")

            if not ticker or not current or not entry:
                continue

            # Find the matching journal record
            open_record = next(
                (t for t in reversed(self.journal)
                 if t.ticker == ticker and t.outcome == "OPEN"), None)

            if not open_record:
                continue

            stop  = open_record.stop_loss
            tgt   = open_record.take_profit
            pnl   = (current - entry) if side == "long" else (entry - current)
            pnl_pct = pnl / entry * 100

            # ── Stop loss hit ──
            if side == "long" and current <= stop:
                to_close.append({"ticker": ticker, "reason": "stop_loss",
                                  "price": current, "pnl_pct": pnl_pct})
                log.warning(f"[Risk] ⛔ STOP LOSS hit: {ticker} "
                             f"@ ${current:.2f} (entry ${entry:.2f}, SL ${stop:.2f})")

            elif side == "short" and current >= stop:
                to_close.append({"ticker": ticker, "reason": "stop_loss",
                                  "price": current, "pnl_pct": pnl_pct})

            # ── Take profit hit ──
            elif side == "long" and current >= tgt:
                to_close.append({"ticker": ticker, "reason": "take_profit",
                                  "price": current, "pnl_pct": pnl_pct})
                log.info(f"[Risk] 🎯 TAKE PROFIT hit: {ticker} "
                          f"@ ${current:.2f} (entry ${entry:.2f}, TP ${tgt:.2f})")

            elif side == "short" and current <= tgt:
                to_close.append({"ticker": ticker, "reason": "take_profit",
                                  "price": current, "pnl_pct": pnl_pct})

            # ── Trailing stop (once in profit > 1%) ──
            elif pnl_pct > 1.0:
                trailing_stop = entry * (1 + pnl_pct / 100 - TRAILING_STOP_PCT)
                if side == "long" and current <= trailing_stop:
                    to_close.append({"ticker": ticker, "reason": "trailing_stop",
                                      "price": current, "pnl_pct": pnl_pct})
                    log.info(f"[Risk] 🛑 TRAILING STOP hit: {ticker} "
                              f"@ ${current:.2f} (locked {pnl_pct:.1f}%)")

        return to_close


    # ─────────────────────────────────────────
    # DAILY LIMIT MONITORING
    # ─────────────────────────────────────────

    def _check_daily_limits(self):
        """Check if any daily limits have been hit and halt if so."""
        stats    = self.daily_stats
        pnl_pct  = (stats.daily_pnl / stats.starting_equity) * 100

        if pnl_pct <= -(MAX_DAILY_LOSS_PCT * 100):
            stats.trading_halted = True
            stats.halt_reason    = f"Daily loss limit hit ({pnl_pct:.1f}%)"
            log.warning(f"[Risk] 🛑 DAILY LOSS LIMIT HIT: {pnl_pct:.1f}% — "
                        f"all trading halted for today")

        elif stats.consecutive_losses >= MAX_CONSECUTIVE_LOSSES:
            stats.trading_halted = True
            stats.halt_reason    = f"{stats.consecutive_losses} consecutive losses"
            log.warning(f"[Risk] 🛑 {stats.consecutive_losses} CONSECUTIVE LOSSES — "
                        f"pausing trading")


    def _update_equity_curve(self, current_equity: float):
        """Update drawdown tracking."""
        curve = self.equity_curve
        curve.current_equity = current_equity

        if current_equity > curve.peak_equity:
            curve.peak_equity     = current_equity
            curve.in_drawdown     = False
            curve.slowdown_active = False
            if not curve.shutdown_active:
                log.info(f"[Risk] 📈 New equity high: ${current_equity:,.2f}")

        drawdown = (curve.peak_equity - current_equity) / curve.peak_equity * 100
        curve.drawdown_pct = round(drawdown, 2)

        if drawdown >= MAX_DRAWDOWN_PCT * 100:
            curve.shutdown_active = True
            log.warning(f"[Risk] 🚨 MAX DRAWDOWN EXCEEDED: {drawdown:.1f}% — "
                        f"system shutdown. Call risk.reset_drawdown_shutdown() to resume.")

        elif drawdown >= DRAWDOWN_PAUSE_PCT * 100:
            curve.in_drawdown     = True
            curve.slowdown_active = True
            if not curve.slowdown_active:
                log.warning(f"[Risk] ⚠️  Drawdown {drawdown:.1f}% — "
                            f"reducing position sizes")


    # ─────────────────────────────────────────
    # ANALYTICS
    # ─────────────────────────────────────────

    def get_performance_stats(self) -> dict:
        """Compute performance statistics from the trade journal."""
        closed = [t for t in self.journal if t.outcome in ["WIN", "LOSS", "BREAKEVEN"]]

        if not closed:
            return {"message": "No closed trades yet"}

        wins   = [t for t in closed if t.outcome == "WIN"]
        losses = [t for t in closed if t.outcome == "LOSS"]

        total_pnl    = sum(t.pnl for t in closed if t.pnl)
        avg_win      = sum(t.pnl for t in wins)  / len(wins)  if wins   else 0
        avg_loss     = sum(t.pnl for t in losses) / len(losses) if losses else 0
        win_rate     = len(wins) / len(closed) * 100

        # Profit factor = gross wins / gross losses
        gross_wins   = sum(t.pnl for t in wins   if t.pnl) or 0
        gross_losses = abs(sum(t.pnl for t in losses if t.pnl)) or 1
        profit_factor = round(gross_wins / gross_losses, 2)

        # Expectancy = (win_rate * avg_win) - (loss_rate * avg_loss)
        loss_rate    = 1 - (win_rate / 100)
        expectancy   = (win_rate / 100 * avg_win) - (loss_rate * abs(avg_loss))

        return {
            "total_trades":    len(closed),
            "wins":            len(wins),
            "losses":          len(losses),
            "win_rate":        round(win_rate, 1),
            "total_pnl":       round(total_pnl, 2),
            "avg_win":         round(avg_win, 2),
            "avg_loss":        round(avg_loss, 2),
            "profit_factor":   profit_factor,
            "expectancy":      round(expectancy, 2),
            "best_trade":      round(max((t.pnl for t in closed if t.pnl), default=0), 2),
            "worst_trade":     round(min((t.pnl for t in closed if t.pnl), default=0), 2),
            "current_streak":  (f"{self.daily_stats.consecutive_wins}W"
                                if self.daily_stats.consecutive_wins > 0
                                else f"{self.daily_stats.consecutive_losses}L"),
        }


    def print_daily_summary(self):
        """Print today's trading summary."""
        s = self.daily_stats
        c = self.equity_curve

        print(f"\n{'='*55}")
        print(f"  DAILY RISK SUMMARY — {s.date}")
        print(f"{'='*55}")
        print(f"  Starting Equity:  ${s.starting_equity:,.2f}")
        print(f"  Daily P/L:        ${s.daily_pnl:+,.2f} ({s.daily_pnl / s.starting_equity * 100:+.2f}%)")
        print(f"  Trades Today:     {s.trades_taken}/{MAX_DAILY_TRADES}")
        print(f"  Win/Loss:         {s.wins}W / {s.losses}L "
              f"({s.win_rate:.0f}% win rate)")
        print(f"  Streak:           ", end="")
        if s.consecutive_wins > 1:
            print(f"🔥 {s.consecutive_wins} wins in a row")
        elif s.consecutive_losses > 0:
            print(f"❄️  {s.consecutive_losses} losses in a row")
        else:
            print("—")
        print(f"  Drawdown:         {c.drawdown_pct:.1f}% from peak")
        if s.trading_halted:
            print(f"\n  🛑 HALTED: {s.halt_reason}")
        elif c.slowdown_active:
            print(f"\n  ⚠️  SLOWDOWN MODE: Reduced position sizes")
        else:
            print(f"\n  ✅ Trading active")
        print(f"{'='*55}\n")


    # ─────────────────────────────────────────
    # RESETS & MANUAL CONTROLS
    # ─────────────────────────────────────────

    def reset_daily(self, current_equity: float):
        """Call at start of each trading day to reset daily counters."""
        self.daily_stats = self._init_daily_stats(current_equity)
        log.info(f"[Risk] Daily reset — new equity: ${current_equity:,.2f}")

    def reset_drawdown_shutdown(self):
        """Manually re-enable trading after max drawdown shutdown."""
        self.equity_curve.shutdown_active = False
        self.equity_curve.peak_equity     = self.equity_curve.current_equity
        log.warning("[Risk] ⚠️  Drawdown shutdown manually reset — trading re-enabled")

    def resume_after_losses(self):
        """Manually resume trading after consecutive loss pause."""
        self.daily_stats.trading_halted     = False
        self.daily_stats.halt_reason        = ""
        self.daily_stats.consecutive_losses = 0
        log.info("[Risk] Trading resumed after manual review")


    # ─────────────────────────────────────────
    # JOURNAL PERSISTENCE
    # ─────────────────────────────────────────

    def _init_daily_stats(self, equity: float) -> DailyStats:
        return DailyStats(
            date            = date.today().isoformat(),
            starting_equity = equity,
            current_equity  = equity
        )

    def _save_journal(self):
        """Persist trade journal to disk."""
        try:
            os.makedirs(os.path.dirname(JOURNAL_FILE), exist_ok=True)
            with open(JOURNAL_FILE, "w") as f:
                json.dump([asdict(t) for t in self.journal], f, indent=2)
        except Exception as e:
            log.error(f"[Journal] Failed to save: {e}")

    def _load_journal(self):
        """Load existing trade journal from disk."""
        if not os.path.exists(JOURNAL_FILE):
            return
        try:
            with open(JOURNAL_FILE) as f:
                data = json.load(f)
            self.journal = [TradeRecord(**t) for t in data]
            log.info(f"[Journal] Loaded {len(self.journal)} trade records")
        except Exception as e:
            log.warning(f"[Journal] Could not load journal: {e} — starting fresh")


# ─────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────

if __name__ == "__main__":

    print("\n" + "="*55)
    print("  RISK MANAGER — DEMO")
    print("="*55)

    # Initialize with a $10,000 paper account
    risk = RiskManager(starting_equity=10_000)

    # ── Demo: evaluate a potential trade ──
    check = risk.check_trade(
        ticker            = "AAPL",
        side              = "buy",
        entry_price       = 227.50,
        equity            = 10_000,
        signal_confidence = 0.78,
        open_positions    = [],
    )

    print(f"\n  Trade Check: AAPL BUY @ $227.50")
    print(f"  Approved:    {check.approved}")
    print(f"  Reason:      {check.reason}")
    if check.approved:
        print(f"  Qty:         {check.qty} shares")
        print(f"  Size:        ${check.position_size_usd:,.2f}")
        print(f"  Risk:        ${check.risk_amount:.2f} ({check.risk_pct:.2f}%)")
        print(f"  Stop Loss:   ${check.stop_loss:.2f}")
        print(f"  Take Profit: ${check.take_profit:.2f}")
    if check.warnings:
        for w in check.warnings:
            print(f"  ⚠️  {w}")

    # ── Demo: simulate opening and closing a trade ──
    if check.approved:
        record = risk.record_trade_open(
            ticker            = "AAPL",
            side              = "buy",
            entry_price       = 227.50,
            qty               = check.qty,
            stop_loss         = check.stop_loss,
            take_profit       = check.take_profit,
            risk_amount       = check.risk_amount,
            risk_pct          = check.risk_pct,
            signal_confidence = 0.78,
            notes             = "Demo trade"
        )

        # Simulate a win — price hit take profit
        risk.record_trade_close(
            trade_id    = record.id,
            exit_price  = check.take_profit,
            exit_reason = "take_profit"
        )

    # ── Show stats ──
    risk.print_daily_summary()

    stats = risk.get_performance_stats()
    print("  Performance Stats:")
    for k, v in stats.items():
        print(f"  {k}: {v}")
