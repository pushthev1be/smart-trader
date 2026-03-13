"""
Trading Bot - LLM Brain
=========================
The central coordinator. Reads all data, consults the signal engine,
checks with risk manager, then makes the final trading decision.

This is where your fine-tuned model plugs in.
For now it uses Ollama (local) with TinyLlama or any model you have.

Architecture:
  Data Pipeline + Scrapers
          ↓
    Signal Engine (quantitative score)
          ↓
    LLM Brain (qualitative reasoning + final call)
          ↓
    Risk Manager (position sizing + safety)
          ↓
    Broker (execute or skip)

The LLM adds value by:
  - Reading the full context and catching things the signal engine misses
  - Understanding nuance in news (e.g. "beat but guidance cut" = bearish)
  - Applying strategy rules in plain English
  - Explaining every decision in human-readable form
  - Overriding the signal engine when context demands it

Install:
  pip install ollama requests

Run a local model:
  curl -fsSL https://ollama.com/install.sh | sh
  ollama pull tinyllama     # fast, runs on 8GB RAM
  ollama serve
"""

import json
import logging
import time
import requests
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

# Ollama config — runs locally, no API key needed
OLLAMA_URL   = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "tinyllama"   # swap for mistral, phi, llama3 etc when available

# Fallback: use a rule-based decision if LLM is unavailable
USE_LLM_FALLBACK = True     # if True, uses signal engine score directly when LLM is down

# Only call the LLM when signal confidence is above this threshold
# Saves compute — no point asking LLM about weak signals
# ULTRA-AGGRESSIVE: lowered for paper trading (was 0.50)
LLM_MIN_CONFIDENCE = 0.20

# LLM decision thresholds
LLM_BUY_KEYWORDS  = ["buy", "long", "bullish", "enter", "purchase", "go long"]
LLM_SELL_KEYWORDS = ["sell", "short", "bearish", "exit", "close", "go short"]
LLM_HOLD_KEYWORDS = ["hold", "wait", "skip", "pass", "avoid", "no trade", "neutral"]

# Loop timing
SCAN_INTERVAL_SECONDS = 60   # how often to scan each ticker (seconds)
MARKET_OPEN_HOUR      = 9    # 9:30 AM ET
MARKET_OPEN_MINUTE    = 30
MARKET_CLOSE_HOUR     = 16   # 4:00 PM ET

LOG_FILE = "logs/bot.log"


# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [BOT] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("brain")


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class BrainDecision:
    """Final decision output from the LLM brain."""
    ticker: str
    timestamp: datetime

    # Final answer
    action: str = "HOLD"          # BUY / SELL / HOLD
    confidence: float = 0.0

    # Where it came from
    llm_used: bool = False
    llm_raw_response: str = ""
    signal_score: float = 0.0

    # Trade parameters (passed to broker)
    qty: float = 0.0
    entry_price: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0

    # Reasoning (logged for review)
    reasoning: str = ""
    key_factors: list = field(default_factory=list)
    overrode_signal: bool = False  # True if LLM disagreed with signal engine
    override_reason: str = ""

    # Skip info
    skip: bool = False
    skip_reason: str = ""


# ─────────────────────────────────────────────
# LLM INTERFACE
# ─────────────────────────────────────────────

def build_trading_prompt(snapshot: dict,
                          scraper: dict,
                          signal: dict,
                          risk_check: dict) -> str:
    """
    Build the prompt sent to the LLM.

    The prompt gives the model everything it needs:
    - Current price and indicators
    - News headlines and sentiment
    - Options flow signal
    - Signal engine score and reasoning
    - Risk parameters already calculated

    The model just needs to make the final call and explain why.
    """
    ticker     = snapshot.get("ticker", "?")
    price      = snapshot.get("price", 0)
    change_pct = snapshot.get("change_pct", 0)
    rel_vol    = snapshot.get("relative_volume", 0)

    ind        = snapshot.get("indicators", {})
    rsi        = ind.get("rsi", "N/A")
    macd       = ind.get("macd", "N/A")
    ema9       = ind.get("ema_9", "N/A")
    ema21      = ind.get("ema_21", "N/A")
    vwap       = ind.get("vwap", "N/A")
    bb_upper   = ind.get("bb_upper", "N/A")
    bb_lower   = ind.get("bb_lower", "N/A")

    # News
    news       = scraper.get("news", {}) if scraper else {}
    news_score = news.get("sentiment", 0)
    headlines  = news.get("top_headlines", [])
    headlines_str = "\n".join(
        f"  - {h.get('headline', h) if isinstance(h, dict) else str(h)[:60]}"
        for h in headlines[:4]
    ) or "  None available"

    # Reddit
    reddit      = scraper.get("reddit", {}) if scraper else {}
    reddit_sent = reddit.get("sentiment", 0)
    reddit_ment = reddit.get("mentions", 0)

    # Options
    opts        = scraper.get("options_flow", {}) if scraper else {}
    opts_signal = opts.get("signal", "NEUTRAL")
    pc_ratio    = opts.get("put_call_ratio", "N/A")

    # Earnings
    earnings    = scraper.get("earnings", {}) if scraper else {}
    earn_date   = earnings.get("next_date", "Unknown")
    earn_days   = earnings.get("days_until", "?")
    analyst_tgt = earnings.get("target_price", "N/A")
    rec         = earnings.get("recommendation", "N/A")

    # Short
    short       = snapshot.get("short_interest", {}) or {}
    squeeze     = short.get("squeeze_potential", "LOW")
    short_pct   = short.get("short_float_pct", 0)

    # Signal engine output
    sig_action  = signal.get("action", "HOLD")
    sig_score   = signal.get("raw_score", 0)
    sig_conf    = signal.get("confidence", 0)
    sig_reasons = signal.get("summary", "")

    # Risk parameters
    qty         = risk_check.get("qty", 0)
    size_usd    = risk_check.get("position_size_usd", 0)
    risk_usd    = risk_check.get("risk_amount", 0)
    sl          = risk_check.get("stop_loss", 0)
    tp          = risk_check.get("take_profit", 0)
    risk_warns  = "\n".join(f"  - {w}" for w in risk_check.get("warnings", []))

    prompt = f"""You are an expert day trader AI assistant. Analyze the following market data 
and make a final trading decision: BUY, SELL, or HOLD.

Be concise, direct, and logical. Base your decision on the data provided.
Do NOT make up information. If data is missing, ignore that factor.

═══════════════════════════════════════
TICKER: {ticker}
PRICE:  ${price:.2f}  ({change_pct:+.2f}% today)
VOLUME: {rel_vol:.1f}x average
═══════════════════════════════════════

TECHNICAL INDICATORS:
  RSI:          {rsi}
  MACD:         {macd}
  EMA 9/21:     {ema9} / {ema21}
  VWAP:         {vwap}
  BB Upper/Lower: {bb_upper} / {bb_lower}

NEWS SENTIMENT: {news_score:+.2f} (-1=bearish, +1=bullish)
Recent Headlines:
{headlines_str}

REDDIT: {reddit_ment} mentions today, sentiment {reddit_sent:+.2f}

OPTIONS FLOW:
  Signal:        {opts_signal}
  Put/Call Ratio: {pc_ratio}

EARNINGS:
  Next Date:    {earn_date} ({earn_days} days away)
  Analyst Target: ${analyst_tgt}
  Recommendation: {rec}

SHORT INTEREST:
  Float Shorted: {short_pct}%
  Squeeze Potential: {squeeze}

═══════════════════════════════════════
SIGNAL ENGINE SAYS: {sig_action}
Score: {sig_score:+.3f}  Confidence: {sig_conf:.0%}
Summary: {sig_reasons[:150]}

═══════════════════════════════════════

RISK PARAMETERS (pre-calculated):
  Shares:       {qty}
  Position:     ${size_usd:,.2f}
  Risk:         ${risk_usd:.2f}
  Stop Loss:    ${sl:.2f}
  Take Profit:  ${tp:.2f}
{('Risk Warnings:\n' + risk_warns) if risk_warns else ''}

═══════════════════════════════════════
YOUR TASK:
1. Review all data above carefully
2. Decide: BUY, SELL, or HOLD
3. Give 2-3 sentences explaining your reasoning
4. Flag any concerns

RESPOND IN THIS EXACT FORMAT:
DECISION: [BUY/SELL/HOLD]
REASONING: [your explanation in 2-3 sentences]
CONCERNS: [any red flags, or "None"]
"""
    return prompt


def query_llm(prompt: str, timeout: int = 30) -> Optional[str]:
    """
    Send prompt to local Ollama instance.
    Returns raw text response or None if unavailable.
    """
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model":  OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,    # low temp = consistent, factual responses
                    "num_predict": 200,    # keep responses short
                }
            },
            timeout=timeout
        )
        if resp.status_code == 200:
            return resp.json().get("response", "").strip()
        else:
            log.warning(f"[LLM] Ollama returned {resp.status_code}")
            return None
    except requests.exceptions.ConnectionError:
        log.warning("[LLM] Ollama not running — falling back to signal engine")
        return None
    except Exception as e:
        log.warning(f"[LLM] Error: {e}")
        return None


def parse_llm_response(response: str) -> tuple:
    """
    Parse the LLM's structured response.
    Returns (action, reasoning, concerns)
    """
    if not response:
        return "HOLD", "No response from LLM", ""

    action    = "HOLD"
    reasoning = ""
    concerns  = ""

    lines = response.strip().split("\n")
    for line in lines:
        line = line.strip()
        if line.upper().startswith("DECISION:"):
            decision_text = line.split(":", 1)[-1].strip().upper()
            if any(kw in decision_text for kw in ["BUY"]):
                action = "BUY"
            elif any(kw in decision_text for kw in ["SELL"]):
                action = "SELL"
            else:
                action = "HOLD"

        elif line.upper().startswith("REASONING:"):
            reasoning = line.split(":", 1)[-1].strip()

        elif line.upper().startswith("CONCERNS:"):
            concerns = line.split(":", 1)[-1].strip()

    # Fallback: scan full text for keywords if structured parse failed
    if not reasoning:
        text_lower = response.lower()
        if any(kw in text_lower for kw in LLM_BUY_KEYWORDS):
            action = "BUY"
        elif any(kw in text_lower for kw in LLM_SELL_KEYWORDS):
            action = "SELL"
        reasoning = response[:300]

    return action, reasoning, concerns


# ─────────────────────────────────────────────
# BRAIN DECISION MAKER
# ─────────────────────────────────────────────

def make_decision(snapshot: dict,
                  scraper: dict,
                  signal: dict,
                  risk_check: dict) -> BrainDecision:
    """
    Core decision function. Combines signal engine + LLM reasoning.

    Flow:
      1. Check for hard skips (earnings, econ events)
      2. If signal confidence too low → HOLD without calling LLM
      3. Call LLM with full context
      4. Compare LLM decision vs signal engine
      5. If they agree → act with conviction
      6. If they disagree → HOLD (safety first)
      7. Return final BrainDecision
    """
    ticker    = snapshot.get("ticker", "?")
    price     = snapshot.get("price", 0)
    timestamp = datetime.now()

    decision = BrainDecision(
        ticker      = ticker,
        timestamp   = timestamp,
        entry_price = price,
        stop_loss   = risk_check.get("stop_loss", 0),
        take_profit = risk_check.get("take_profit", 0),
        qty         = risk_check.get("qty", 0),
    )

    # ── Hard skips ──
    skip_reason = snapshot.get("skip_reason")
    if skip_reason:
        decision.skip        = True
        decision.skip_reason = skip_reason
        decision.action      = "HOLD"
        decision.reasoning   = f"Skipped: {skip_reason}"
        log.info(f"[Brain] {ticker} SKIPPED — {skip_reason}")
        return decision

    if scraper:
        earn = scraper.get("earnings", {})
        if earn.get("too_close"):
            reason = f"Earnings in {earn.get('days_until','?')} days"
            decision.skip        = True
            decision.skip_reason = reason
            decision.action      = "HOLD"
            log.info(f"[Brain] {ticker} SKIPPED — {reason}")
            return decision

    # ── Risk check blocked ──
    if not risk_check.get("approved", False):
        decision.skip        = True
        decision.skip_reason = risk_check.get("reason", "Risk check failed")
        decision.action      = "HOLD"
        log.info(f"[Brain] {ticker} BLOCKED by risk manager — {decision.skip_reason}")
        return decision

    # ── Signal confidence too low — don't waste LLM call ──
    sig_confidence = signal.get("confidence", 0)
    sig_action     = signal.get("action", "HOLD")
    sig_score      = signal.get("raw_score", 0)

    decision.signal_score = sig_score

    if sig_confidence < LLM_MIN_CONFIDENCE or sig_action == "HOLD":
        decision.action     = "HOLD"
        decision.confidence = sig_confidence
        decision.llm_used   = False
        decision.reasoning  = (f"Signal confidence {sig_confidence:.0%} below threshold "
                               f"— holding")
        log.info(f"[Brain] {ticker} HOLD — weak signal ({sig_confidence:.0%})")
        return decision

    # ── Call LLM ──
    log.info(f"[Brain] {ticker} — calling LLM (signal={sig_action}, "
             f"confidence={sig_confidence:.0%})...")

    prompt       = build_trading_prompt(snapshot, scraper, signal, risk_check)
    llm_response = query_llm(prompt)

    if llm_response:
        decision.llm_used         = True
        decision.llm_raw_response = llm_response

        llm_action, reasoning, concerns = parse_llm_response(llm_response)

        decision.reasoning   = reasoning
        decision.key_factors = [concerns] if concerns and concerns.lower() != "none" else []

        log.info(f"[Brain] {ticker} LLM says: {llm_action}")
        log.info(f"[Brain] Reasoning: {reasoning[:100]}...")

        # ── Agreement check ──
        if llm_action == sig_action:
            # Full agreement — act with conviction
            decision.action     = llm_action
            decision.confidence = min(sig_confidence * 1.1, 1.0)  # boost on agreement
            log.info(f"[Brain] {ticker} ✅ LLM and signal agree: {llm_action}")

        elif llm_action == "HOLD" and sig_action in ["BUY", "SELL"]:
            # LLM is more cautious — respect it
            decision.action        = "HOLD"
            decision.confidence    = sig_confidence * 0.5
            decision.overrode_signal = True
            decision.override_reason = f"LLM overrode signal engine: {reasoning[:80]}"
            log.info(f"[Brain] {ticker} ⚠️  LLM overrode signal to HOLD")

        elif sig_action in ["BUY", "SELL"] and llm_action in ["BUY", "SELL"] \
                and llm_action != sig_action:
            # Direct contradiction — don't trade
            decision.action        = "HOLD"
            decision.confidence    = 0.0
            decision.overrode_signal = True
            decision.override_reason = (f"LLM says {llm_action}, signal says {sig_action} "
                                         f"— contradiction, holding")
            log.warning(f"[Brain] {ticker} ❌ Contradiction: "
                        f"signal={sig_action}, LLM={llm_action} → HOLD")
        else:
            decision.action     = llm_action
            decision.confidence = sig_confidence

    else:
        # LLM unavailable — fall back to signal engine
        if USE_LLM_FALLBACK:
            decision.action     = sig_action
            decision.confidence = sig_confidence * 0.85  # slight discount for no LLM
            decision.llm_used   = False
            decision.reasoning  = (f"LLM unavailable — using signal engine directly "
                                   f"({sig_action}, {sig_confidence:.0%})")
            log.warning(f"[Brain] {ticker} LLM fallback: {sig_action}")
        else:
            decision.action    = "HOLD"
            decision.reasoning = "LLM unavailable and fallback disabled — holding"
            log.warning(f"[Brain] {ticker} LLM down, fallback disabled → HOLD")

    return decision


# ─────────────────────────────────────────────
# TEST / STANDALONE
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "="*55)
    print("  LLM BRAIN — STANDALONE TEST")
    print("="*55)

    # ── Test the LLM connection ──
    print("\n[1] Testing Ollama connection...")
    test_resp = query_llm("Say only the word READY if you can read this.")
    if test_resp:
        print(f"  ✅ LLM online: {test_resp[:50]}")
    else:
        print("  ⚠️  LLM offline — will use signal engine fallback")
        print("  To start Ollama: ollama serve")
        print(f"  To pull model:   ollama pull {OLLAMA_MODEL}")

    # ── Demo decision with mock data ──
    print("\n[2] Testing decision engine with demo data...")

    demo_snapshot = {
        "ticker": "AAPL", "price": 227.50, "change_pct": 1.8,
        "relative_volume": 1.6, "skip_reason": None,
        "indicators": {
            "rsi": 32.0, "macd": 0.12, "ema_9": 228.5, "ema_21": 226.0,
            "vwap": 226.0, "bb_upper": 235.0, "bb_lower": 221.0,
        },
        "short_interest": {
            "short_float_pct": 5.2, "squeeze_potential": "LOW",
        },
    }

    demo_signal = {
        "action": "BUY", "confidence": 0.78, "raw_score": 0.72,
        "summary": "RSI oversold, MACD bullish, options flow bullish",
    }

    demo_risk = {
        "approved": True, "reason": "All checks passed",
        "qty": 4.0, "position_size_usd": 910.0, "risk_amount": 18.20,
        "stop_loss": 222.95, "take_profit": 236.60, "warnings": [],
    }

    decision = make_decision(demo_snapshot, {}, demo_signal, demo_risk)

    print(f"\n  {'='*45}")
    print(f"  FINAL DECISION: {decision.action}")
    print(f"  Confidence:     {decision.confidence:.0%}")
    print(f"  LLM Used:       {decision.llm_used}")
    print(f"  Reasoning:      {decision.reasoning[:120]}")
    if decision.overrode_signal:
        print(f"  Override:       {decision.override_reason}")
    print(f"  {'='*45}")

    print("\n✅ LLM Brain component ready for integration.")
