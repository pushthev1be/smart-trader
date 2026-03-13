"""
Trading Bot - Data Pipeline v2
================================
Data Sources:
  1. Price / OHLCV data          (yfinance)
  2. Technical indicators        (pandas-ta)
  3. News headlines + sentiment  (NewsAPI)
  4. Reddit sentiment            (PRAW)
  5. Options flow                (yfinance options chain)  ← NEW
  6. Earnings dates & targets    (yfinance)                ← NEW
  7. Economic calendar           (ForexFactory scrape)     ← NEW
  8. Short interest              (yfinance)                ← NEW

Install:
  pip install -r requirements.txt

API Keys needed:
  - NewsAPI:  https://newsapi.org        (free, 100 req/day)
  - Reddit:   reddit.com/prefs/apps      (free)
  No keys needed for options, earnings, short interest, or economic calendar.
"""

import os
import requests
import praw
import yfinance as yf
import pandas as pd
import pandas_ta as ta
from bs4 import BeautifulSoup
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

NEWS_API_KEY     = os.getenv("NEWS_API_KEY", "your_newsapi_key_here")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "your_reddit_client_id")
REDDIT_SECRET    = os.getenv("REDDIT_SECRET", "your_reddit_secret")
REDDIT_USER      = os.getenv("REDDIT_USER", "your_reddit_username")
HEADERS          = {"User-Agent": "Mozilla/5.0 (compatible; TradingBot/2.0)"}


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class OptionsFlow:
    put_call_ratio: float = 0.0
    unusual_calls: list = field(default_factory=list)
    unusual_puts: list = field(default_factory=list)
    iv_percentile: float = 0.0
    total_call_volume: int = 0
    total_put_volume: int = 0
    options_signal: str = "NEUTRAL"  # BULLISH / BEARISH / NEUTRAL


@dataclass
class EarningsInfo:
    next_earnings_date: Optional[str] = None
    days_until_earnings: Optional[int] = None
    earnings_too_close: bool = False     # True = avoid trading
    analyst_target_price: Optional[float] = None
    analyst_recommendation: Optional[str] = None
    upside_to_target: Optional[float] = None


@dataclass
class EconomicEvent:
    date: str = ""
    time: str = ""
    event: str = ""
    impact: str = ""  # HIGH / MEDIUM / LOW


@dataclass
class ShortData:
    short_float_pct: float = 0.0
    short_ratio: float = 0.0
    squeeze_potential: str = "LOW"  # HIGH / MEDIUM / LOW
    shares_short: int = 0


@dataclass
class MarketSnapshot:
    ticker: str
    timestamp: datetime

    # Price
    price: float = 0.0
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    volume: int = 0
    change_pct: float = 0.0
    avg_volume: int = 0
    relative_volume: float = 0.0

    # Indicators
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_lower: Optional[float] = None
    bb_mid: Optional[float] = None
    ema_9: Optional[float] = None
    ema_21: Optional[float] = None
    vwap: Optional[float] = None

    # Sentiment
    news_headlines: list = field(default_factory=list)
    news_sentiment_score: float = 0.0
    reddit_mentions: int = 0
    reddit_sentiment_score: float = 0.0

    # New data sources
    options: Optional[OptionsFlow] = None
    earnings: Optional[EarningsInfo] = None
    economic_events: list = field(default_factory=list)
    high_impact_event_today: bool = False
    short_data: Optional[ShortData] = None

    # Final decision
    signal: str = "HOLD"
    confidence: float = 0.0
    skip_reason: Optional[str] = None


# ─────────────────────────────────────────────
# 1. PRICE DATA
# ─────────────────────────────────────────────

def fetch_price_data(ticker: str, period: str = "5d", interval: str = "15m") -> pd.DataFrame:
    print(f"[Price] Fetching OHLCV for {ticker}...")
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False)
        if df.empty:
            print(f"[Price] WARNING: No data returned")
            return pd.DataFrame()
        df.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in df.columns]
        print(f"[Price] {len(df)} candles fetched")
        return df
    except Exception as e:
        print(f"[Price] ERROR: {e}")
        return pd.DataFrame()


# ─────────────────────────────────────────────
# 2. TECHNICAL INDICATORS
# ─────────────────────────────────────────────

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    print("[Indicators] Calculating...")
    df["rsi"] = ta.rsi(df["close"], length=14)
    macd = ta.macd(df["close"], fast=12, slow=26, signal=9)
    if macd is not None:
        df["macd"]        = macd["MACD_12_26_9"]
        df["macd_signal"] = macd["MACDs_12_26_9"]
        df["macd_hist"]   = macd["MACDh_12_26_9"]
    
    # Bollinger Bands — with fallback for different pandas-ta versions
    bb = ta.bbands(df["close"], length=20, std=2)
    if bb is not None:
        # Try standard column names first
        try:
            df["bb_upper"] = bb["BBU_20_2.0"]
            df["bb_mid"]   = bb["BBM_20_2.0"]
            df["bb_lower"] = bb["BBL_20_2.0"]
        except KeyError:
            # Fallback for different pandas-ta versions
            # Find the columns that look like BBANDS upper/middle/lower
            cols = list(bb.columns)
            bb_cols = [c for c in cols if "BB" in c.upper()]
            if len(bb_cols) >= 3:
                bb_cols = sorted(bb_cols)  # Sort to ensure consistent order
                df["bb_upper"] = bb[bb_cols[-1]]  # Last is upper
                df["bb_mid"]   = bb[bb_cols[1]]   # Middle is middle
                df["bb_lower"] = bb[bb_cols[0]]   # First is lower
            else:
                # If all else fails, calculate manually
                df["bb_upper"] = df["close"].rolling(20).mean() + df["close"].rolling(20).std() * 2
                df["bb_mid"]   = df["close"].rolling(20).mean()
                df["bb_lower"] = df["close"].rolling(20).mean() - df["close"].rolling(20).std() * 2
    
    df["ema_9"]  = ta.ema(df["close"], length=9)
    df["ema_21"] = ta.ema(df["close"], length=21)
    df["vwap"]   = ta.vwap(df["high"], df["low"], df["close"], df["volume"])
    return df


def get_latest_indicators(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    last = df.iloc[-1]
    return {k: round(float(last.get(k, 0) or 0), 4) for k in
            ["rsi", "macd", "macd_signal", "macd_hist",
             "bb_upper", "bb_mid", "bb_lower", "ema_9", "ema_21", "vwap"]}


# ─────────────────────────────────────────────
# 3. NEWS SENTIMENT
# ─────────────────────────────────────────────

BULLISH_WORDS = ["surge", "rally", "beat", "profit", "growth", "upgrade",
                 "record", "strong", "bullish", "buy", "outperform", "rise", "soar"]
BEARISH_WORDS = ["crash", "fall", "miss", "loss", "decline", "downgrade",
                 "weak", "bearish", "sell", "underperform", "drop", "cut", "plunge"]

def simple_sentiment(text: str) -> float:
    text = text.lower()
    bull = sum(1 for w in BULLISH_WORDS if w in text)
    bear = sum(1 for w in BEARISH_WORDS if w in text)
    total = bull + bear
    return round((bull - bear) / total, 2) if total else 0.0

def fetch_news(ticker: str, company_name: str = "", max_articles: int = 10) -> tuple:
    if NEWS_API_KEY == "your_newsapi_key_here":
        print("[News] WARNING: No API key, skipping.")
        return [], 0.0
    print(f"[News] Fetching for {ticker}...")
    query = company_name or ticker
    url = (f"https://newsapi.org/v2/everything?q={query}"
           f"&sortBy=publishedAt&pageSize={max_articles}&language=en&apiKey={NEWS_API_KEY}")
    try:
        data = requests.get(url, timeout=10).json()
        if data.get("status") != "ok":
            return [], 0.0
        headlines, scores = [], []
        for a in data.get("articles", []):
            t = a.get("title", "")
            if t:
                headlines.append(t)
                scores.append(simple_sentiment(t))
        avg = round(sum(scores) / len(scores), 2) if scores else 0.0
        print(f"[News] {len(headlines)} headlines, sentiment: {avg}")
        return headlines, avg
    except Exception as e:
        print(f"[News] ERROR: {e}")
        return [], 0.0


# ─────────────────────────────────────────────
# 4. REDDIT SENTIMENT
# ─────────────────────────────────────────────

def fetch_reddit_sentiment(ticker: str, limit: int = 25) -> tuple:
    if REDDIT_CLIENT_ID == "your_reddit_client_id":
        print("[Reddit] WARNING: No credentials, skipping.")
        return 0, 0.0
    print(f"[Reddit] Searching for ${ticker}...")
    try:
        reddit = praw.Reddit(client_id=REDDIT_CLIENT_ID, client_secret=REDDIT_SECRET,
                             user_agent=f"trading_bot:v2.0 (by /u/{REDDIT_USER})")
        mentions, scores = 0, []
        for sub in ["wallstreetbets", "stocks", "investing", "StockMarket"]:
            for post in reddit.subreddit(sub).search(
                    f"${ticker}", limit=limit, sort="new", time_filter="day"):
                mentions += 1
                scores.append(simple_sentiment(f"{post.title} {post.selftext}"))
        avg = round(sum(scores) / len(scores), 2) if scores else 0.0
        print(f"[Reddit] {mentions} mentions, sentiment: {avg}")
        return mentions, avg
    except Exception as e:
        print(f"[Reddit] ERROR: {e}")
        return 0, 0.0


# ─────────────────────────────────────────────
# 5. OPTIONS FLOW  (NEW)
# ─────────────────────────────────────────────

def fetch_options_flow(ticker: str, current_price: float) -> OptionsFlow:
    """
    Analyzes the options chain to detect smart money positioning.

    Key signals:
    - Put/Call ratio < 0.7  = bullish (more calls being bought)
    - Put/Call ratio > 1.3  = bearish (more puts being bought)
    - Unusual volume = contracts with volume > 3x open interest (fresh bets)
    - High IV = market expects a big move coming
    """
    print(f"[Options] Fetching options chain for {ticker}...")
    flow = OptionsFlow()
    try:
        stock = yf.Ticker(ticker)
        expirations = stock.options
        if not expirations:
            print("[Options] No options data.")
            return flow

        chain = stock.option_chain(expirations[0])
        calls, puts = chain.calls, chain.puts

        flow.total_call_volume = int(calls["volume"].fillna(0).sum())
        flow.total_put_volume  = int(puts["volume"].fillna(0).sum())

        if flow.total_call_volume > 0:
            flow.put_call_ratio = round(flow.total_put_volume / flow.total_call_volume, 2)

        # Unusual activity: volume > 3x open interest = new money flowing in
        for df_opt, target_list in [(calls, flow.unusual_calls), (puts, flow.unusual_puts)]:
            unusual = df_opt[df_opt["volume"] > (df_opt["openInterest"] * 3)].nlargest(3, "volume")
            for _, row in unusual.iterrows():
                target_list.append({
                    "strike": row["strike"],
                    "expiry": expirations[0],
                    "volume": int(row["volume"]),
                    "oi":     int(row["openInterest"]),
                    "iv":     round(float(row["impliedVolatility"]) * 100, 1),
                })

        # ATM implied volatility as proxy for IV percentile
        atm = calls.iloc[(calls["strike"] - current_price).abs().argsort()[:3]]
        avg_iv = atm["impliedVolatility"].mean()
        flow.iv_percentile = round(float(avg_iv) * 100, 1) if avg_iv else 0.0

        if flow.put_call_ratio < 0.7 and flow.unusual_calls:
            flow.options_signal = "BULLISH"
        elif flow.put_call_ratio > 1.3 and flow.unusual_puts:
            flow.options_signal = "BEARISH"

        print(f"[Options] P/C: {flow.put_call_ratio}, IV: {flow.iv_percentile}%, "
              f"Signal: {flow.options_signal}, "
              f"Unusual calls: {len(flow.unusual_calls)}, puts: {len(flow.unusual_puts)}")
        return flow
    except Exception as e:
        print(f"[Options] ERROR: {e}")
        return flow


# ─────────────────────────────────────────────
# 6. EARNINGS & ANALYST DATA  (NEW)
# ─────────────────────────────────────────────

def fetch_earnings_info(ticker: str, current_price: float) -> EarningsInfo:
    """
    Fetches upcoming earnings date and analyst consensus.

    Why this matters:
    - Stocks are unpredictable within 3 days of earnings (IV crush, gap risk)
    - Analyst targets show institutional fair value consensus
    - Bot automatically pauses trading when earnings are too close
    """
    print(f"[Earnings] Fetching for {ticker}...")
    info = EarningsInfo()
    try:
        stock    = yf.Ticker(ticker)
        yf_info  = stock.info

        target = yf_info.get("targetMeanPrice")
        rec    = yf_info.get("recommendationKey", "").upper()
        info.analyst_target_price   = round(float(target), 2) if target else None
        info.analyst_recommendation = rec or None
        if target and current_price > 0:
            info.upside_to_target = round((float(target) - current_price) / current_price * 100, 1)

        calendar = stock.calendar
        if calendar is not None and not calendar.empty:
            try:
                earnings_date = pd.Timestamp(calendar.columns[0])
                today         = pd.Timestamp(datetime.now().date())
                days_until    = (earnings_date - today).days
                info.next_earnings_date  = earnings_date.strftime("%Y-%m-%d")
                info.days_until_earnings = int(days_until)
                info.earnings_too_close  = 0 <= days_until <= 3
                if info.earnings_too_close:
                    print(f"[Earnings] ⚠️  EARNINGS IN {days_until} DAYS — will pause trading!")
            except Exception:
                pass

        print(f"[Earnings] Target: ${info.analyst_target_price}, "
              f"Rec: {info.analyst_recommendation}, "
              f"Next: {info.next_earnings_date} ({info.days_until_earnings}d away)")
        return info
    except Exception as e:
        print(f"[Earnings] ERROR: {e}")
        return info


# ─────────────────────────────────────────────
# 7. ECONOMIC CALENDAR  (NEW)
# ─────────────────────────────────────────────

HIGH_IMPACT_KEYWORDS = [
    "fed", "fomc", "interest rate", "cpi", "inflation", "nonfarm",
    "payroll", "gdp", "unemployment", "powell", "rate decision", "pce"
]

def fetch_economic_calendar() -> tuple:
    """
    Scrapes today's economic calendar from ForexFactory (free, no API key needed).

    Bot automatically pauses on high-impact days.
    Fed announcements alone can move SPY 2-3% in seconds —
    no algorithm should be trading through that blindly.
    """
    print("[EconCal] Fetching today's economic calendar...")
    events, high_impact_today = [], False
    try:
        resp = requests.get("https://www.forexfactory.com/calendar", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "lxml")
        rows = soup.select("tr.calendar__row")
        today_str   = datetime.now().strftime("%b %d").lstrip("0")
        current_date = ""

        for row in rows:
            date_cell = row.select_one("td.calendar__date span")
            if date_cell:
                current_date = date_cell.get_text(strip=True)
            if today_str not in current_date:
                continue

            event_cell  = row.select_one("td.calendar__event")
            time_cell   = row.select_one("td.calendar__time")
            impact_cell = row.select_one("td.calendar__impact span")
            if not event_cell:
                continue

            impact_class = str(impact_cell.get("class", [])) if impact_cell else ""
            impact = "HIGH" if "high" in impact_class else "MEDIUM" if "medium" in impact_class else "LOW"

            event_name = event_cell.get_text(strip=True)
            event_time = time_cell.get_text(strip=True) if time_cell else ""

            events.append(EconomicEvent(
                date=current_date, time=event_time, event=event_name, impact=impact))

            if impact == "HIGH" and any(kw in event_name.lower() for kw in HIGH_IMPACT_KEYWORDS):
                high_impact_today = True
                print(f"[EconCal] ⚠️  HIGH IMPACT: {event_name} at {event_time}")

        print(f"[EconCal] {len(events)} events today, high impact: {high_impact_today}")
        return events, high_impact_today
    except Exception as e:
        print(f"[EconCal] ERROR (non-critical): {e}")
        return [], False


# ─────────────────────────────────────────────
# 8. SHORT INTEREST  (NEW)
# ─────────────────────────────────────────────

def fetch_short_interest(ticker: str) -> ShortData:
    """
    Fetches short interest data via yfinance.

    High short interest + bullish catalyst = short squeeze potential.
    - Short float > 20% + ratio > 5 = HIGH squeeze potential
    - Shorts forced to buy = accelerates upward move
    """
    print(f"[Short] Fetching short interest for {ticker}...")
    data = ShortData()
    try:
        info         = yf.Ticker(ticker).info
        shares_short = info.get("sharesShort", 0)
        float_shares = info.get("floatShares", 0)
        short_ratio  = info.get("shortRatio", 0)

        data.shares_short = int(shares_short) if shares_short else 0
        data.short_ratio  = round(float(short_ratio), 2) if short_ratio else 0.0
        if float_shares and shares_short:
            data.short_float_pct = round(shares_short / float_shares * 100, 1)

        if data.short_float_pct > 20 and data.short_ratio > 5:
            data.squeeze_potential = "HIGH"
        elif data.short_float_pct > 10 or data.short_ratio > 3:
            data.squeeze_potential = "MEDIUM"

        print(f"[Short] Float shorted: {data.short_float_pct}%, "
              f"Ratio: {data.short_ratio}d, Squeeze: {data.squeeze_potential}")
        return data
    except Exception as e:
        print(f"[Short] ERROR: {e}")
        return data


# ─────────────────────────────────────────────
# 9. UNIFIED SNAPSHOT
# ─────────────────────────────────────────────

def get_market_snapshot(ticker: str, company_name: str = "") -> MarketSnapshot:
    """
    Master function — pulls ALL 8 data sources into one MarketSnapshot object.
    This is the single input the signal engine and LLM brain will use.
    """
    snapshot = MarketSnapshot(ticker=ticker, timestamp=datetime.now())

    # Price + Indicators
    df = fetch_price_data(ticker, period="5d", interval="15m")
    if not df.empty:
        df   = add_indicators(df)
        last = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else last

        snapshot.price           = round(float(last["close"]), 2)
        snapshot.open            = round(float(last["open"]), 2)
        snapshot.high            = round(float(last["high"]), 2)
        snapshot.low             = round(float(last["low"]), 2)
        snapshot.volume          = int(last["volume"])
        snapshot.change_pct      = round(
            (float(last["close"]) - float(prev["close"])) / float(prev["close"]) * 100, 2)
        avg_vol                  = df["volume"].mean()
        snapshot.avg_volume      = int(avg_vol)
        snapshot.relative_volume = round(snapshot.volume / avg_vol, 2) if avg_vol > 0 else 0.0

        for k, v in get_latest_indicators(df).items():
            setattr(snapshot, k, v)

    # News
    headlines, news_score              = fetch_news(ticker, company_name)
    snapshot.news_headlines            = headlines
    snapshot.news_sentiment_score      = news_score

    # Reddit
    mentions, reddit_score             = fetch_reddit_sentiment(ticker)
    snapshot.reddit_mentions           = mentions
    snapshot.reddit_sentiment_score    = reddit_score

    # Options flow
    snapshot.options                   = fetch_options_flow(ticker, snapshot.price)

    # Earnings & analyst
    snapshot.earnings                  = fetch_earnings_info(ticker, snapshot.price)

    # Economic calendar
    events, high_impact                = fetch_economic_calendar()
    snapshot.economic_events           = events
    snapshot.high_impact_event_today   = high_impact

    # Short interest
    snapshot.short_data                = fetch_short_interest(ticker)

    # Safety overrides — these ALWAYS take priority over any signal
    if snapshot.earnings and snapshot.earnings.earnings_too_close:
        snapshot.signal      = "HOLD"
        snapshot.skip_reason = (f"Earnings in {snapshot.earnings.days_until_earnings} days "
                                f"— too risky to trade")
    elif snapshot.high_impact_event_today:
        snapshot.signal      = "HOLD"
        snapshot.skip_reason = "High-impact economic event today — automated trading paused"

    return snapshot


def snapshot_to_dict(s: MarketSnapshot) -> dict:
    """Serialize snapshot to dict for logging, dashboards, or LLM input."""
    return {
        "ticker":           s.ticker,
        "timestamp":        s.timestamp.isoformat(),
        "price":            s.price,
        "change_pct":       s.change_pct,
        "volume":           s.volume,
        "relative_volume":  s.relative_volume,
        "skip_reason":      s.skip_reason,

        "indicators": {
            "rsi":         s.rsi,
            "macd":        s.macd,
            "macd_signal": s.macd_signal,
            "macd_hist":   s.macd_hist,
            "bb_upper":    s.bb_upper,
            "bb_lower":    s.bb_lower,
            "ema_9":       s.ema_9,
            "ema_21":      s.ema_21,
            "vwap":        s.vwap,
        },

        "sentiment": {
            "news_score":      s.news_sentiment_score,
            "news_headlines":  s.news_headlines[:3],
            "reddit_mentions": s.reddit_mentions,
            "reddit_score":    s.reddit_sentiment_score,
        },

        "options_flow": {
            "put_call_ratio":    s.options.put_call_ratio    if s.options else None,
            "signal":            s.options.options_signal    if s.options else None,
            "iv_percentile":     s.options.iv_percentile     if s.options else None,
            "total_call_vol":    s.options.total_call_volume if s.options else None,
            "total_put_vol":     s.options.total_put_volume  if s.options else None,
            "unusual_calls":     s.options.unusual_calls     if s.options else [],
            "unusual_puts":      s.options.unusual_puts      if s.options else [],
        },

        "earnings": {
            "next_date":      s.earnings.next_earnings_date    if s.earnings else None,
            "days_until":     s.earnings.days_until_earnings   if s.earnings else None,
            "too_close":      s.earnings.earnings_too_close    if s.earnings else False,
            "analyst_target": s.earnings.analyst_target_price  if s.earnings else None,
            "recommendation": s.earnings.analyst_recommendation if s.earnings else None,
            "upside_pct":     s.earnings.upside_to_target      if s.earnings else None,
        },

        "economic_calendar": {
            "high_impact_today": s.high_impact_event_today,
            "events": [
                {"time": e.time, "event": e.event, "impact": e.impact}
                for e in s.economic_events if e.impact in ["HIGH", "MEDIUM"]
            ],
        },

        "short_interest": {
            "short_float_pct":  s.short_data.short_float_pct   if s.short_data else None,
            "short_ratio":      s.short_data.short_ratio        if s.short_data else None,
            "squeeze_potential": s.short_data.squeeze_potential if s.short_data else None,
        },
    }


# ─────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    import json

    ticker  = "AAPL"   # swap for any ticker you want to trade
    company = "Apple"

    print(f"\n{'='*55}")
    print(f"  FULL DATA PIPELINE v2 — {ticker}")
    print(f"{'='*55}\n")

    snapshot = get_market_snapshot(ticker, company_name=company)

    print(f"\n{'='*55}")
    print("  MARKET SNAPSHOT OUTPUT")
    print(f"{'='*55}")
    print(json.dumps(snapshot_to_dict(snapshot), indent=2))

    if snapshot.skip_reason:
        print(f"\n[SKIP] TRADING PAUSED: {snapshot.skip_reason}")
    else:
        print(f"\n✅  Pipeline complete — ready for signal engine.")
