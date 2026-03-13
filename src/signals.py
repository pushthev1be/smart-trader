"""
Trading Bot - Signal Engine
=============================
Takes the full MarketSnapshot + ScraperResult and outputs
a trading decision: BUY / SELL / HOLD with a confidence score.

How it works:
  Each data source votes with a score from -1.0 to +1.0
  Scores are weighted by reliability and combined into a final signal.
  Only trades when confidence is high enough AND signals agree.

Scoring weights:
  Technical indicators  — 40% (most reliable for day trading)
  Options flow          — 25% (smart money signal)
  News sentiment        — 20% (catalyst driven)
  Reddit sentiment      — 10% (momentum/hype)
  Short interest        — 5%  (squeeze potential bonus)

Thresholds:
  confidence >= 0.65  → BUY
  confidence <= -0.65 → SELL
  anything in between → HOLD
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

# Minimum confidence to act on a signal (0.0 - 1.0)
# Higher = fewer trades but higher quality
# ULTRA-AGGRESSIVE MODE: Paper trading - maximize trade frequency for testing
BUY_THRESHOLD  =  0.25
SELL_THRESHOLD = -0.25

# Signal weights (must sum to 1.0)
# ULTRA-AGGRESSIVE: Heavy weight on technical + options (smart money)
WEIGHTS = {
    "technical":   0.50,  # was 0.40 - more weight to price action
    "options":     0.30,  # was 0.25 - boost smart money signal
    "news":        0.15,  # was 0.20 - reduce hype signals
    "reddit":      0.03,  # was 0.10 - minimize noise
    "short":       0.02,  # was 0.05
}

# RSI levels
RSI_OVERSOLD   = 30   # was 35 - catch more oversold (ultra-aggressive)
RSI_OVERBOUGHT = 55   # was 65 - catch more overbought (ultra-aggressive)

# Volume confirmation — relative volume must exceed this to confirm signal
MIN_RELATIVE_VOLUME = 1.0   # was 1.2 - no volume requirement (max frequency)


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class ComponentScore:
    """Score from a single analysis component."""
    name: str
    score: float        # -1.0 to +1.0
    weight: float
    weighted: float     # score * weight
    reason: str         # human-readable explanation
    signals: list = field(default_factory=list)  # individual signals that contributed


@dataclass
class TradeSignal:
    """Final signal output from the signal engine."""
    ticker: str
    timestamp: datetime

    # Final decision
    action: str         # BUY / SELL / HOLD
    confidence: float   # 0.0 to 1.0
    raw_score: float    # weighted sum before normalization (-1.0 to +1.0)

    # Component breakdown
    components: list = field(default_factory=list)

    # Context
    price: float = 0.0
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None

    # Why the bot made this decision
    summary: str = ""
    reasoning: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    # Skip flags (override everything)
    skip: bool = False
    skip_reason: str = ""

    @property
    def risk_reward_ratio(self) -> float:
        """Calculate risk/reward ratio from entry/SL/TP."""
        if not (self.entry_price and self.stop_loss and self.take_profit):
            return 0.0
        risk = abs(self.entry_price - self.stop_loss)
        reward = abs(self.take_profit - self.entry_price)
        return reward / risk if risk > 0 else 0.0


# ─────────────────────────────────────────────
# COMPONENT SCORERS
# ─────────────────────────────────────────────

def score_technicals(snapshot: dict) -> ComponentScore:
    """
    Scores technical indicators.
    Weight: 40% — most reliable for short-term day trading decisions.

    Signals analyzed:
    - RSI: oversold/overbought
    - MACD: crossover direction
    - Bollinger Bands: price position
    - EMA crossover: trend direction
    - VWAP: price above/below institutional average
    - Relative volume: confirms the move
    """
    signals  = []
    score    = 0.0
    total_w  = 0.0

    ind = snapshot.get("indicators", {})

    rsi        = ind.get("rsi")
    macd       = ind.get("macd_line")
    macd_sig   = ind.get("macd_signal")
    macd_hist  = ind.get("macd_hist")
    bb_upper   = ind.get("bb_upper")
    bb_lower   = ind.get("bb_lower")
    bb_mid     = ind.get("bb_mid")
    ema_9      = ind.get("ema_9")
    ema_21     = ind.get("ema_21")
    vwap       = ind.get("vwap")
    price      = snapshot.get("price", 0)
    rel_vol    = snapshot.get("relative_volume", 0)

    # ── RSI (weight: 25% of technical score) ──
    if rsi is not None:
        w = 0.25
        total_w += w
        if rsi < RSI_OVERSOLD:
            s = (RSI_OVERSOLD - rsi) / RSI_OVERSOLD  # stronger signal the lower it is
            score += s * w
            signals.append(f"RSI {rsi:.1f} — oversold (bullish)")
        elif rsi > RSI_OVERBOUGHT:
            s = -((rsi - RSI_OVERBOUGHT) / (100 - RSI_OVERBOUGHT))
            score += s * w
            signals.append(f"RSI {rsi:.1f} — overbought (bearish)")
        else:
            signals.append(f"RSI {rsi:.1f} — neutral")

    # ── MACD crossover (weight: 25%) ──
    if macd is not None and macd_sig is not None:
        w = 0.25
        total_w += w
        if macd > macd_sig:
            # Bullish crossover — stronger if histogram is growing
            strength = min(abs(macd_hist or 0) / (abs(macd) + 0.0001), 1.0)
            s = 0.5 + (strength * 0.5)
            score += s * w
            signals.append(f"MACD {macd:.4f} > Signal {macd_sig:.4f} (bullish crossover)")
        else:
            strength = min(abs(macd_hist or 0) / (abs(macd) + 0.0001), 1.0)
            s = -(0.5 + (strength * 0.5))
            score += s * w
            signals.append(f"MACD {macd:.4f} < Signal {macd_sig:.4f} (bearish crossover)")

    # ── Bollinger Bands (weight: 20%) ──
    if all(v is not None for v in [bb_upper, bb_lower, bb_mid, price]):
        w = 0.20
        total_w += w
        bb_range = bb_upper - bb_lower
        if bb_range > 0:
            position = (price - bb_lower) / bb_range  # 0 = at lower band, 1 = at upper band
            if position < 0.2:
                score += 0.8 * w
                signals.append(f"Price near lower BB ${bb_lower:.2f} — oversold bounce potential")
            elif position > 0.8:
                score -= 0.8 * w
                signals.append(f"Price near upper BB ${bb_upper:.2f} — overbought")
            else:
                signals.append(f"Price within BB bands")

    # ── EMA crossover (weight: 20%) ──
    if ema_9 is not None and ema_21 is not None:
        w = 0.20
        total_w += w
        if ema_9 > ema_21:
            spread = (ema_9 - ema_21) / ema_21
            s = min(spread * 50, 1.0)  # normalize
            score += s * w
            signals.append(f"EMA9 ${ema_9:.2f} > EMA21 ${ema_21:.2f} — uptrend")
        else:
            spread = (ema_21 - ema_9) / ema_21
            s = -min(spread * 50, 1.0)
            score += s * w
            signals.append(f"EMA9 ${ema_9:.2f} < EMA21 ${ema_21:.2f} — downtrend")

    # ── VWAP (weight: 10%) ──
    if vwap is not None and price > 0:
        w = 0.10
        total_w += w
        if price > vwap:
            score += 0.6 * w
            signals.append(f"Price ${price:.2f} above VWAP ${vwap:.2f} — institutional bullish")
        else:
            score -= 0.6 * w
            signals.append(f"Price ${price:.2f} below VWAP ${vwap:.2f} — institutional bearish")

    # ── Volume confirmation (bonus/penalty, not weighted) ──
    if rel_vol > MIN_RELATIVE_VOLUME:
        score *= 1.15  # amplify signal when volume confirms
        signals.append(f"High relative volume {rel_vol:.1f}x confirms signal")
    elif rel_vol < 0.8:
        score *= 0.75  # dampen signal on low volume
        signals.append(f"Low volume {rel_vol:.1f}x — weak signal")

    # Normalize to -1.0 / +1.0
    final = max(-1.0, min(1.0, score / max(total_w, 0.01)))

    return ComponentScore(
        name     = "Technical Indicators",
        score    = round(final, 3),
        weight   = WEIGHTS["technical"],
        weighted = round(final * WEIGHTS["technical"], 3),
        reason   = f"Technical score: {final:+.2f}",
        signals  = signals
    )


def score_options(snapshot: dict) -> ComponentScore:
    """
    Scores options flow data.
    Weight: 25% — options show where smart money is positioning.

    Logic:
    - Put/Call ratio < 0.7 = institutions buying calls = bullish
    - Put/Call ratio > 1.3 = institutions buying puts = bearish
    - Unusual call activity = strong bullish
    - Unusual put activity = strong bearish
    """
    signals = []
    score   = 0.0

    opts = snapshot.get("options_flow", {})
    if not opts or not opts.get("put_call_ratio"):
        return ComponentScore("Options Flow", 0.0, WEIGHTS["options"], 0.0,
                              "No options data", ["Options data unavailable"])

    pc_ratio      = opts.get("put_call_ratio", 1.0)
    signal        = opts.get("signal", "NEUTRAL")
    unusual_calls = opts.get("unusual_calls", opts.get("top_calls", []))
    unusual_puts  = opts.get("unusual_puts", opts.get("top_puts", []))

    # Put/call ratio
    if pc_ratio < 0.5:
        score = 0.9
        signals.append(f"P/C ratio {pc_ratio:.2f} — very bullish (heavy call buying)")
    elif pc_ratio < 0.7:
        score = 0.6
        signals.append(f"P/C ratio {pc_ratio:.2f} — bullish (more calls than puts)")
    elif pc_ratio > 2.0:
        score = -0.9
        signals.append(f"P/C ratio {pc_ratio:.2f} — very bearish (heavy put buying)")
    elif pc_ratio > 1.3:
        score = -0.6
        signals.append(f"P/C ratio {pc_ratio:.2f} — bearish (more puts than calls)")
    else:
        score = 0.0
        signals.append(f"P/C ratio {pc_ratio:.2f} — neutral")

    # Unusual activity boosts confidence
    if unusual_calls:
        score = min(1.0, score + 0.2)
        signals.append(f"{len(unusual_calls)} unusual call order(s) — institutional bullish bet")

    if unusual_puts:
        score = max(-1.0, score - 0.2)
        signals.append(f"{len(unusual_puts)} unusual put order(s) — institutional bearish bet")

    # Override with signal label if available
    if signal == "BULLISH" and score < 0.4:
        score = max(score, 0.5)
    elif signal == "BEARISH" and score > -0.4:
        score = min(score, -0.5)

    return ComponentScore(
        name     = "Options Flow",
        score    = round(score, 3),
        weight   = WEIGHTS["options"],
        weighted = round(score * WEIGHTS["options"], 3),
        reason   = f"Options signal: {signal}",
        signals  = signals
    )


def score_news(snapshot: dict, scraper_result: dict = None) -> ComponentScore:
    """
    Scores news sentiment.
    Weight: 20% — news drives short-term catalysts.

    Uses both sentiment score and volume of coverage.
    More headlines covering same direction = stronger signal.
    """
    signals = []
    score   = 0.0

    # Get sentiment from snapshot or scraper result
    sentiment = 0.0
    n_headlines = 0

    if scraper_result:
        sentiment   = scraper_result.get("news_sentiment", 0.0)
        n_headlines = len(scraper_result.get("all_headlines", []))
        top = scraper_result.get("all_headlines", [])[:3]
        for h in top:
            signals.append(f"{h.get('headline','')[:70]} (sentiment: {h.get('sentiment', 0):+.1f})")
    else:
        sentiment = snapshot.get("sentiment", {}).get("news_sentiment", 0.0) or 0.0
        n_headlines = len(snapshot.get("sentiment", {}).get("news_headlines", []))

    # Scale by coverage volume — 10+ headlines is high coverage
    coverage_boost = min(n_headlines / 10.0, 1.0)
    score = sentiment * (0.7 + 0.3 * coverage_boost)

    if sentiment > 0.3:
        signals.append(f"Positive news sentiment {sentiment:+.2f} across {n_headlines} articles")
    elif sentiment < -0.3:
        signals.append(f"Negative news sentiment {sentiment:+.2f} across {n_headlines} articles")
    else:
        signals.append(f"Neutral news sentiment {sentiment:+.2f}")

    return ComponentScore(
        name     = "News Sentiment",
        score    = round(score, 3),
        weight   = WEIGHTS["news"],
        weighted = round(score * WEIGHTS["news"], 3),
        reason   = f"News sentiment: {sentiment:+.2f} ({n_headlines} articles)",
        signals  = signals
    )


def score_reddit(snapshot: dict, scraper_result: dict = None) -> ComponentScore:
    """
    Scores Reddit sentiment.
    Weight: 10% — useful for momentum/squeeze plays but noisy.

    Weighted by post score (upvotes) not just mention count.
    High-upvote bullish posts count more than low-quality spam.
    """
    signals = []
    score   = 0.0

    if scraper_result:
        mentions  = scraper_result.get("reddit_mentions", 0)
        sentiment = scraper_result.get("reddit_sentiment", 0.0)
        top_posts = scraper_result.get("reddit_posts", [])[:2]
    else:
        mentions  = snapshot.get("sentiment", {}).get("reddit_mentions", 0)
        sentiment = snapshot.get("sentiment", {}).get("reddit_sentiment", 0.0) or 0.0
        top_posts = []

    if mentions == 0:
        return ComponentScore("Reddit Sentiment", 0.0, WEIGHTS["reddit"], 0.0,
                              "No Reddit mentions", ["No mentions found today"])

    # Boost signal when there's high engagement
    mention_boost = min(mentions / 20.0, 1.0)  # 20+ mentions = max boost
    score = sentiment * (0.6 + 0.4 * mention_boost)

    signals.append(f"{mentions} Reddit mentions, avg sentiment: {sentiment:+.2f}")

    for p in top_posts:
        signals.append(f"r/{p.get('subreddit','')} — \"{p.get('title','')[:60]}\" "
                       f"(score: {p.get('score', 0)}, sentiment: {p.get('sentiment', 0):+.1f})")

    return ComponentScore(
        name     = "Reddit Sentiment",
        score    = round(score, 3),
        weight   = WEIGHTS["reddit"],
        weighted = round(score * WEIGHTS["reddit"], 3),
        reason   = f"Reddit: {mentions} mentions, sentiment {sentiment:+.2f}",
        signals  = signals
    )


def score_short_interest(snapshot: dict) -> ComponentScore:
    """
    Scores short interest data.
    Weight: 5% — bonus signal for squeeze potential.

    High short interest alone isn't a signal.
    High short interest + bullish everything else = squeeze potential bonus.
    """
    signals = []
    score   = 0.0

    short = snapshot.get("short_interest", {})
    if not short:
        return ComponentScore("Short Interest", 0.0, WEIGHTS["short"], 0.0,
                              "No short data", ["Short data unavailable"])

    short_pct = short.get("short_float_pct", 0)
    ratio     = short.get("short_ratio", 0)
    squeeze   = short.get("squeeze_potential", "LOW")

    if squeeze == "HIGH":
        score = 0.7
        signals.append(f"HIGH squeeze potential — {short_pct}% float shorted, {ratio}d to cover")
    elif squeeze == "MEDIUM":
        score = 0.3
        signals.append(f"MEDIUM squeeze potential — {short_pct}% float shorted")
    else:
        score = 0.0
        signals.append(f"Low short interest {short_pct}% — no squeeze play")

    return ComponentScore(
        name     = "Short Interest",
        score    = round(score, 3),
        weight   = WEIGHTS["short"],
        weighted = round(score * WEIGHTS["short"], 3),
        reason   = f"Squeeze potential: {squeeze}",
        signals  = signals
    )


# ─────────────────────────────────────────────
# SIGNAL AGGREGATOR
# ─────────────────────────────────────────────

def check_signal_agreement(components: list) -> tuple[bool, str]:
    """
    Check if major components agree on direction.
    Avoids trading when indicators contradict each other.

    Returns (signals_agree, warning_message)
    """
    # Get directional vote from each component
    votes = []
    for c in components:
        if c.score > 0.2:
            votes.append("BULL")
        elif c.score < -0.2:
            votes.append("BEAR")
        else:
            votes.append("NEUTRAL")

    bull_count = votes.count("BULL")
    bear_count = votes.count("BEAR")
    total      = len(votes)

    # Require at least 3 of 5 components to agree
    if bull_count >= 3 or bear_count >= 3:
        return True, ""

    if bull_count > 0 and bear_count > 0:
        return False, (f"Mixed signals: {bull_count} bullish, {bear_count} bearish — holding")

    return False, "Insufficient signal strength across components"


def calculate_entry_levels(price: float, action: str,
                            stop_loss_pct: float = 0.02,
                            take_profit_pct: float = 0.04) -> dict:
    """Calculate suggested entry, stop loss, and take profit levels."""
    if action == "BUY":
        return {
            "entry":       round(price, 2),
            "stop_loss":   round(price * (1 - stop_loss_pct), 2),
            "take_profit": round(price * (1 + take_profit_pct), 2),
            "risk_reward": f"1:{take_profit_pct/stop_loss_pct:.1f}",
        }
    elif action == "SELL":
        return {
            "entry":       round(price, 2),
            "stop_loss":   round(price * (1 + stop_loss_pct), 2),
            "take_profit": round(price * (1 - take_profit_pct), 2),
            "risk_reward": f"1:{take_profit_pct/stop_loss_pct:.1f}",
        }
    return {}


# ─────────────────────────────────────────────
# MASTER SIGNAL FUNCTION
# ─────────────────────────────────────────────

def generate_trade_signal(snapshot: dict, scraper_result: dict = None) -> TradeSignal:
    """
    Master function — takes snapshot + scraper data, runs all scorers,
    aggregates into a final BUY / SELL / HOLD decision.

    Args:
        snapshot:       dict from snapshot_to_dict() in data_pipeline.py
        scraper_result: dict from result_to_dict() in scrapers.py (optional)

    Returns:
        TradeSignal with full decision breakdown
    """
    ticker    = snapshot.get("ticker", "UNKNOWN")
    price     = snapshot.get("price", 0.0)
    timestamp = datetime.now()

    result = TradeSignal(
        ticker    = ticker,
        timestamp = timestamp,
        action    = "HOLD",
        confidence = 0.0,
        raw_score  = 0.0,
        price      = price,
    )

    # ── Safety overrides — check BEFORE scoring ──
    skip_reason = snapshot.get("skip_reason")
    if skip_reason:
        result.skip        = True
        result.skip_reason = skip_reason
        result.action      = "HOLD"
        result.summary     = f"⛔ Skipping: {skip_reason}"
        return result

    # Earnings too close (from scraper)
    if scraper_result:
        earnings = scraper_result.get("earnings", {})
        if earnings and earnings.get("too_close"):
            days = earnings.get("days_until", "?")
            result.skip        = True
            result.skip_reason = f"Earnings in {days} days — too risky"
            result.action      = "HOLD"
            result.summary     = f"⛔ Skipping: {result.skip_reason}"
            return result

    # ── Run all component scorers ──
    components = [
        score_technicals(snapshot),
        score_options(scraper_result or snapshot),
        score_news(snapshot, scraper_result),
        score_reddit(snapshot, scraper_result),
        score_short_interest(snapshot),
    ]
    result.components = components

    # ── Weighted sum ──
    raw_score = sum(c.weighted for c in components)
    result.raw_score = round(raw_score, 4)

    # ── Normalize confidence to 0.0 - 1.0 ──
    result.confidence = round(abs(raw_score), 3)

    # ── Check signal agreement ──
    agree, disagree_warning = check_signal_agreement(components)
    if not agree:
        result.warnings.append(disagree_warning)

    # ── Final signal decision ──
    if raw_score >= BUY_THRESHOLD and agree:
        result.action = "BUY"
    elif raw_score <= SELL_THRESHOLD and agree:
        result.action = "SELL"
    else:
        result.action = "HOLD"
        if not agree:
            result.reasoning.append(disagree_warning)

    # ── Entry levels ──
    if result.action in ["BUY", "SELL"] and price > 0:
        levels = calculate_entry_levels(price, result.action)
        result.entry_price       = levels.get("entry")
        result.stop_loss   = levels.get("stop_loss")
        result.take_profit = levels.get("take_profit")

    # ── Build summary ──
    top_signals = []
    for c in sorted(components, key=lambda x: abs(x.score), reverse=True):
        if c.signals:
            top_signals.append(f"{c.name}: {c.signals[0]}")

    result.reasoning = top_signals[:4]
    result.summary = (
        f"{result.action} signal for {ticker} @ ${price:.2f} "
        f"(confidence: {result.confidence:.0%}, raw: {result.raw_score:+.3f})"
    )

    return result


def print_signal_report(signal: TradeSignal):
    """Print a clean, readable signal report to the console."""

    emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡"}.get(signal.action, "⚪")

    print(f"\n{'='*55}")
    print(f"  SIGNAL REPORT — {signal.ticker}")
    print(f"{'='*55}")
    print(f"  Decision:   {emoji} {signal.action}")
    print(f"  Price:      ${signal.price:.2f}")
    print(f"  Confidence: {signal.confidence:.0%}")
    print(f"  Raw Score:  {signal.raw_score:+.3f}")

    if signal.skip:
        print(f"\n  ⛔ SKIPPED: {signal.skip_reason}")
        return

    if signal.action in ["BUY", "SELL"]:
        print(f"\n  Entry:       ${signal.entry_price:.2f}")
        print(f"  Stop Loss:   ${signal.stop_loss:.2f}")
        print(f"  Take Profit: ${signal.take_profit:.2f}")
        print(f"  R/R Ratio:   {signal.risk_reward_ratio:.2f}:1")

    print(f"\n  Component Scores:")
    print(f"  {'─'*45}")
    for c in signal.components:
        bar_len  = int(abs(c.score) * 10)
        direction = "▶" if c.score >= 0 else "◀"
        bar      = direction * bar_len
        print(f"  {c.name:<22} {c.score:+.2f}  {bar:<12} (w={c.weight})")

    print(f"\n  Key Reasons:")
    for r in signal.reasoning:
        print(f"  • {r}")

    if signal.warnings:
        print(f"\n  ⚠️  Warnings:")
        for w in signal.warnings:
            print(f"  • {w}")

    print(f"{'='*55}\n")


def signal_to_dict(s: TradeSignal) -> dict:
    """Serialize TradeSignal for logging or passing to broker."""
    return {
        "ticker":     s.ticker,
        "timestamp":  s.timestamp.isoformat(),
        "action":     s.action,
        "confidence": s.confidence,
        "raw_score":  s.raw_score,
        "price":      s.price,
        "skip":       s.skip,
        "skip_reason": s.skip_reason,
        "entry_levels": {
            "entry":       s.entry_price,
            "stop_loss":   s.stop_loss,
            "take_profit": s.take_profit,
            "risk_reward": f"1:{s.risk_reward_ratio:.2f}" if s.risk_reward_ratio > 0 else "N/A",
        },
        "components": [
            {"name": c.name, "score": c.score, "weight": c.weight,
             "weighted": c.weighted, "signals": c.signals}
            for c in s.components
        ],
        "reasoning": s.reasoning,
        "warnings":    s.warnings,
        "summary":     s.summary,
    }
