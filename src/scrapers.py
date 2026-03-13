"""
Trading Bot - Scraper Suite
=============================
Replaces all API dependencies with direct scrapers.

Scrapers:
  1. Google News          — headlines + sentiment
  2. Yahoo Finance News   — backup headlines
  3. Reddit               — sentiment (no login needed)
  4. StockAnalysis.com    — earnings dates + financials
  5. Unusual Whales       — options flow

Anti-block features:
  - Rotating user agents
  - Random delays between requests
  - Retry logic with backoff
  - Polite sequential execution (not parallel)
  - Session reuse with realistic headers

Install:
  pip install requests beautifulsoup4 lxml pandas
"""

import time
import random
import requests
import pandas as pd
from bs4 import BeautifulSoup
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
import logging

log = logging.getLogger("scrapers")

# ================================
# ANTI-BLOCK CONFIG
# ================================

# Rotating user agents — mimics real browsers
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) "
    "Gecko/20100101 Firefox/123.0",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.3 Safari/605.1.15",

    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]

# Delay range between requests (seconds) — looks more human
MIN_DELAY = 2.0
MAX_DELAY = 5.0

# Max retries per scraper
MAX_RETRIES = 3


def get_headers() -> dict:
    """Return realistic browser headers with a random user agent."""
    return {
        "User-Agent":      random.choice(USER_AGENTS),
        "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection":      "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control":   "max-age=0",
    }


def polite_delay():
    """Sleep a random amount to avoid looking like a bot."""
    delay = random.uniform(MIN_DELAY, MAX_DELAY)
    time.sleep(delay)


def safe_get(url: str, retries: int = MAX_RETRIES, timeout: int = 15) -> Optional[requests.Response]:
    """
    GET request with retry logic and backoff.
    Returns None if all retries fail.
    """
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=get_headers(), timeout=timeout)
            if resp.status_code == 200:
                return resp
            elif resp.status_code == 429:
                # Rate limited — wait longer
                wait = (attempt + 1) * 10
                log.warning(f"Rate limited (429), waiting {wait}s...")
                time.sleep(wait)
            elif resp.status_code in [403, 404]:
                log.warning(f"HTTP {resp.status_code} for {url} — skipping")
                return None
            else:
                log.warning(f"HTTP {resp.status_code} — retrying ({attempt+1}/{retries})")
                time.sleep((attempt + 1) * 3)
        except requests.exceptions.Timeout:
            log.warning(f"Timeout — retrying ({attempt+1}/{retries})")
            time.sleep((attempt + 1) * 3)
        except requests.exceptions.ConnectionError:
            log.warning(f"Connection error — retrying ({attempt+1}/{retries})")
            time.sleep((attempt + 1) * 5)
        except Exception as e:
            log.error(f"ERROR: {e}")
            return None
    log.warning(f"All {retries} retries failed for {url}")
    return None


# ─────────────────────────────────────────────
# SENTIMENT SCORING
# ─────────────────────────────────────────────

BULLISH_WORDS = [
    "surge", "rally", "beat", "profit", "growth", "upgrade", "record",
    "strong", "bullish", "buy", "outperform", "rise", "soar", "gain",
    "positive", "higher", "boost", "exceed", "breakthrough", "recover"
]
BEARISH_WORDS = [
    "crash", "fall", "miss", "loss", "decline", "downgrade", "weak",
    "bearish", "sell", "underperform", "drop", "cut", "plunge", "slide",
    "negative", "lower", "concern", "disappoints", "warning", "risk"
]

def score_sentiment(text: str) -> float:
    """Score text sentiment from -1.0 (bearish) to +1.0 (bullish)."""
    if not text:
        return 0.0
    text  = text.lower()
    bull  = sum(1 for w in BULLISH_WORDS if w in text)
    bear  = sum(1 for w in BEARISH_WORDS if w in text)
    total = bull + bear
    return round((bull - bear) / total, 2) if total else 0.0


# ─────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────

@dataclass
class NewsResult:
    source: str
    headline: str
    url: str = ""
    published: str = ""
    sentiment: float = 0.0


@dataclass
class RedditPost:
    subreddit: str
    title: str
    score: int = 0
    comments: int = 0
    sentiment: float = 0.0
    url: str = ""


@dataclass
class EarningsData:
    next_earnings_date: Optional[str] = None
    days_until: Optional[int] = None
    too_close: bool = False          # within 3 days
    eps_estimate: Optional[float] = None
    revenue_estimate: Optional[str] = None
    analyst_target: Optional[float] = None
    recommendation: Optional[str] = None
    upside_pct: Optional[float] = None
    pe_ratio: Optional[float] = None
    market_cap: Optional[str] = None


@dataclass
class OptionsFlowData:
    put_call_ratio: Optional[float] = None
    unusual_activity: list = field(default_factory=list)
    top_calls: list = field(default_factory=list)
    top_puts: list = field(default_factory=list)
    signal: str = "NEUTRAL"          # BULLISH / BEARISH / NEUTRAL
    source_available: bool = False


@dataclass
class ScraperResult:
    """Unified result from all scrapers for a given ticker."""
    ticker: str
    timestamp: datetime

    # News
    google_news: list = field(default_factory=list)
    yahoo_news: list = field(default_factory=list)
    all_headlines: list = field(default_factory=list)
    news_sentiment: float = 0.0

    # Reddit
    reddit_posts: list = field(default_factory=list)
    reddit_mentions: int = 0
    reddit_sentiment: float = 0.0

    # Earnings + Financials
    earnings: Optional[EarningsData] = None

    # Options flow
    options_flow: Optional[OptionsFlowData] = None

    # Errors / warnings
    errors: list = field(default_factory=list)


# ==================================================
# GOOGLE NEWS SCRAPER
# ==================================================

def scrape_google_news(ticker: str, company_name: str = "") -> list:
    """
    Scrapes Google News RSS feed for a ticker/company.
    Uses the public RSS endpoint — no login, no API key.

    Returns list of NewsResult objects.
    """
    log.info(f"[Google News] Scraping for {ticker}...")
    results = []

    # Search both ticker and company name for better coverage
    queries = [ticker]
    if company_name:
        queries.append(company_name.replace(" ", "+"))

    for query in queries:
        url  = f"https://news.google.com/rss/search?q={query}+stock&hl=en-US&gl=US&ceid=US:en"
        resp = safe_get(url)
        if not resp:
            continue

        try:
            soup  = BeautifulSoup(resp.text, "lxml-xml")
            items = soup.find_all("item")

            for item in items[:8]:  # top 8 per query
                title = item.find("title")
                link  = item.find("link")
                pubdate = item.find("pubDate")

                if not title:
                    continue

                headline = title.get_text(strip=True)
                # Google News titles include source — strip it
                if " - " in headline:
                    headline = headline.rsplit(" - ", 1)[0]

                results.append(NewsResult(
                    source    = "Google News",
                    headline  = headline,
                    url       = link.get_text(strip=True) if link else "",
                    published = pubdate.get_text(strip=True) if pubdate else "",
                    sentiment = score_sentiment(headline)
                ))

        except Exception as e:
            log.warning(f"Parse error: {e}")

        polite_delay()

    # Deduplicate by headline
    seen = set()
    unique = []
    for r in results:
        if r.headline not in seen:
            seen.add(r.headline)
            unique.append(r)

    log.info(f"[Google News] Found {len(unique)} unique headlines")
    return unique


# ==================================================
# YAHOO FINANCE NEWS SCRAPER
# ==================================================

def scrape_yahoo_news(ticker: str) -> list:
    """
    Scrapes Yahoo Finance news section for a ticker.
    Acts as a backup/supplement to Google News.
    """
    log.info(f"[Yahoo News] Scraping for {ticker}...")
    results = []

    url  = f"https://finance.yahoo.com/quote/{ticker}/news/"
    resp = safe_get(url)
    if not resp:
        log.warning(f"Failed to fetch page")
        return results

    try:
        soup     = BeautifulSoup(resp.text, "lxml")

        # Yahoo Finance news items
        articles = soup.select("li.js-stream-content") or soup.select("div[data-testid='news-item']")

        # Fallback: grab any h3 links in the news area
        if not articles:
            articles = soup.select("h3 a")

        for item in articles[:10]:
            # Try to get headline text
            title_el = item.select_one("h3") or item.select_one("a")
            if not title_el:
                if item.name == "a":
                    title_el = item
                else:
                    continue

            headline = title_el.get_text(strip=True)
            if len(headline) < 10:
                continue

            link = title_el.get("href", "") if title_el.name == "a" else ""
            if link and link.startswith("/"):
                link = "https://finance.yahoo.com" + link

            results.append(NewsResult(
                source    = "Yahoo Finance",
                headline  = headline,
                url       = link,
                sentiment = score_sentiment(headline)
            ))

        polite_delay()

    except Exception as e:
        log.warning(f"Parse error: {e}")

    log.info(f"[Yahoo News] Found {len(results)} headlines")
    return results


# ─────────────────────────────────────────────
# 3. REDDIT SCRAPER (no login needed)
# ─────────────────────────────────────────────

def scrape_reddit(ticker: str) -> list:
    """
    Scrapes Reddit for ticker mentions using Reddit's public JSON API.
    No auth needed.

    Searches: wallstreetbets, stocks, investing, StockMarket
    """
    log.info(f"[Reddit] Scraping for ${ticker}...")
    posts = []
    subreddits = ["wallstreetbets", "stocks", "investing", "StockMarket"]

    for sub in subreddits:
        # Reddit's public JSON endpoint — no login needed
        url  = f"https://www.reddit.com/r/{sub}/search.json?q=%24{ticker}&sort=new&t=day&limit=10"
        resp = safe_get(url)

        if not resp:
            continue

        try:
            data     = resp.json()
            children = data.get("data", {}).get("children", [])

            for child in children:
                post_data = child.get("data", {})
                title     = post_data.get("title", "")
                selftext  = post_data.get("selftext", "")

                if not title:
                    continue

                # Only count posts that actually mention the ticker
                full_text = f"{title} {selftext}".lower()
                if f"${ticker.lower()}" not in full_text and ticker.lower() not in full_text:
                    continue

                posts.append(RedditPost(
                    subreddit = sub,
                    title     = title,
                    score     = int(post_data.get("score", 0)),
                    comments  = int(post_data.get("num_comments", 0)),
                    sentiment = score_sentiment(f"{title} {selftext}"),
                    url       = f"https://reddit.com{post_data.get('permalink', '')}"
                ))

        except Exception as e:
            log.warning(f"Parse error for r/{sub}: {e}")

        polite_delay()

    log.info(f"[Reddit] Found {len(posts)} relevant posts")
    return posts


# ─────────────────────────────────────────────
# 4. STOCKANALYSIS.COM SCRAPER
# ─────────────────────────────────────────────

def scrape_stock_analysis(ticker: str, current_price: float = 0.0) -> EarningsData:
    """
    Scrapes StockAnalysis.com for:
    - Next earnings date
    - EPS and revenue estimates
    - Analyst price targets
    - Key financials (P/E, market cap)
    """
    log.info(f"[StockAnalysis] Scraping {ticker}...")
    data = EarningsData()

    # ── Earnings page ──
    earnings_url = f"https://stockanalysis.com/stocks/{ticker.lower()}/forecast/"
    resp = safe_get(earnings_url)

    if resp:
        try:
            soup = BeautifulSoup(resp.text, "lxml")

            # Next earnings date
            for row in soup.select("td, th, div, span"):
                text = row.get_text(strip=True)
                if "earnings date" in text.lower():
                    parent = row.find_parent("tr")
                    if parent:
                        cells = parent.find_all("td")
                        for cell in cells:
                            cell_text = cell.get_text(strip=True)
                            if any(month in cell_text for month in
                                   ["Jan","Feb","Mar","Apr","May","Jun",
                                    "Jul","Aug","Sep","Oct","Nov","Dec"]):
                                try:
                                    for fmt in ["%b %d, %Y", "%B %d, %Y", "%b %Y"]:
                                        try:
                                            earnings_dt = datetime.strptime(cell_text.strip(), fmt)
                                            data.next_earnings_date = earnings_dt.strftime("%Y-%m-%d")
                                            days_until = (earnings_dt - datetime.now()).days
                                            data.days_until = days_until
                                            data.too_close = 0 <= days_until <= 3
                                            if data.too_close:
                                                log.warning(f"⚠️  Earnings in {days_until} days!")
                                            break
                                        except ValueError:
                                            continue
                                except Exception:
                                    pass

            # EPS estimate
            tables = soup.find_all("table")
            for table in tables:
                headers = [th.get_text(strip=True).lower() for th in table.find_all("th")]
                if "eps estimate" in " ".join(headers) or "estimate" in " ".join(headers):
                    rows = table.find_all("tr")
                    for row in rows[1:3]:
                        cells = [td.get_text(strip=True) for td in row.find_all("td")]
                        if cells and len(cells) >= 2:
                            try:
                                eps_str = cells[1].replace("$", "").replace(",", "")
                                data.eps_estimate = float(eps_str)
                                break
                            except (ValueError, IndexError):
                                pass

        except Exception as e:
            log.warning(f"Parse error: {e}")

        polite_delay()

    # ── Main quote page for analyst target + financials ──
    quote_url = f"https://stockanalysis.com/stocks/{ticker.lower()}/"
    resp2 = safe_get(quote_url)

    if resp2:
        try:
            soup2 = BeautifulSoup(resp2.text, "lxml")

            all_rows = soup2.find_all("tr")
            for row in all_rows:
                cells = row.find_all("td")
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    value = cells[1].get_text(strip=True)

                    if "price target" in label or "analyst target" in label:
                        try:
                            data.analyst_target = float(value.replace("$", "").replace(",", ""))
                            if current_price > 0 and data.analyst_target:
                                data.upside_pct = round(
                                    (data.analyst_target - current_price) / current_price * 100, 1)
                        except ValueError:
                            pass

                    elif "p/e ratio" in label or "pe ratio" in label:
                        try:
                            data.pe_ratio = float(value.replace(",", ""))
                        except ValueError:
                            pass

                    elif "market cap" in label:
                        data.market_cap = value

                    elif "analyst rating" in label or "recommendation" in label:
                        data.recommendation = value.upper()

            # Check for analyst rating in summary boxes
            for el in soup2.select("div, span"):
                text = el.get_text(strip=True).upper()
                if text in ["STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL"]:
                    if not data.recommendation:
                        data.recommendation = text

        except Exception as e:
            log.warning(f"Parse error: {e}")

        polite_delay()

    log.info(f"[StockAnalysis] Earnings: {data.next_earnings_date} "
             f"({data.days_until}d), Target: ${data.analyst_target}, "
             f"Rec: {data.recommendation}")
    return data


# ─────────────────────────────────────────────
# 5. UNUSUAL WHALES OPTIONS FLOW SCRAPER
# ─────────────────────────────────────────────

def scrape_unusual_whales(ticker: str) -> OptionsFlowData:
    """
    Scrapes Unusual Whales for options flow data.
    Falls back to yfinance if content is gated.
    """
    log.info(f"[Unusual Whales] Scraping options flow for {ticker}...")
    flow = OptionsFlowData()

    url  = f"https://unusualwhales.com/ticker/{ticker.upper()}"
    resp = safe_get(url)

    if not resp or "login" in resp.url.lower():
        log.info(f"Gated content — falling back to yfinance options")
        flow = _fallback_options_yfinance(ticker)
        return flow

    try:
        soup = BeautifulSoup(resp.text, "lxml")
        flow.source_available = True

        # Look for options flow table
        tables = soup.find_all("table")
        for table in tables:
            headers = [th.get_text(strip=True).lower() for th in table.find_all("th")]

            if any(h in ["strike", "expiry", "type", "volume", "premium"] for h in headers):
                rows = table.find_all("tr")[1:]

                for row in rows[:15]:
                    cells = [td.get_text(strip=True) for td in row.find_all("td")]
                    if len(cells) < 4:
                        continue

                    try:
                        entry = {"ticker": ticker, "raw": cells}
                        row_text = " ".join(cells).upper()
                        if "CALL" in row_text:
                            flow.top_calls.append(entry)
                        elif "PUT" in row_text:
                            flow.top_puts.append(entry)

                    except Exception:
                        pass

        # Determine signal from call/put balance
        total_calls = len(flow.top_calls)
        total_puts  = len(flow.top_puts)
        total       = total_calls + total_puts

        if total > 0:
            flow.put_call_ratio = round(total_puts / total_calls, 2) if total_calls > 0 else 99.0

            if flow.put_call_ratio < 0.7:
                flow.signal = "BULLISH"
            elif flow.put_call_ratio > 1.3:
                flow.signal = "BEARISH"

    except Exception as e:
        log.warning(f"Parse error: {e}")
        flow = _fallback_options_yfinance(ticker)
        return flow

    polite_delay()
    log.info(f"[Unusual Whales] Calls: {total_calls}, Puts: {total_puts}, "
             f"P/C: {flow.put_call_ratio}, Signal: {flow.signal}")
    return flow


def _fallback_options_yfinance(ticker: str) -> OptionsFlowData:
    """
    Fallback options analysis using yfinance when Unusual Whales is gated.
    """
    log.info(f"[Options Fallback] Using yfinance options chain for {ticker}...")
    flow = OptionsFlowData()

    try:
        import yfinance as yf
        stock       = yf.Ticker(ticker)
        expirations = stock.options

        if not expirations:
            return flow

        chain = stock.option_chain(expirations[0])
        calls = chain.calls
        puts  = chain.puts

        total_call_vol = int(calls["volume"].fillna(0).sum())
        total_put_vol  = int(puts["volume"].fillna(0).sum())

        if total_call_vol > 0:
            flow.put_call_ratio = round(total_put_vol / total_call_vol, 2)

        # Unusual = volume > 3x open interest
        for df_opt, target in [(calls, flow.top_calls), (puts, flow.top_puts)]:
            unusual = df_opt[df_opt["volume"] > (df_opt["openInterest"] * 3)].nlargest(5, "volume")
            for _, row in unusual.iterrows():
                target.append({
                    "strike":  row["strike"],
                    "volume":  int(row["volume"]),
                    "oi":      int(row["openInterest"]),
                    "iv":      round(float(row["impliedVolatility"]) * 100, 1),
                    "expiry":  expirations[0],
                })

        flow.unusual_activity = flow.top_calls + flow.top_puts
        flow.source_available = True

        if flow.put_call_ratio and flow.put_call_ratio < 0.7 and flow.top_calls:
            flow.signal = "BULLISH"
        elif flow.put_call_ratio and flow.put_call_ratio > 1.3 and flow.top_puts:
            flow.signal = "BEARISH"

        log.info(f"[Options Fallback] P/C: {flow.put_call_ratio}, Signal: {flow.signal}")

    except Exception as e:
        log.warning(f"ERROR: {e}")

    return flow


# ─────────────────────────────────────────────
# MASTER SCRAPER FUNCTION
# ─────────────────────────────────────────────

def run_all_scrapers(ticker: str,
                     company_name: str = "",
                     current_price: float = 0.0) -> ScraperResult:
    """
    Runs all scrapers sequentially (safe mode — one at a time).
    Returns a unified ScraperResult object.
    """
    result = ScraperResult(ticker=ticker, timestamp=datetime.now())

    log.info(f"\n[SCRAPERS] {ticker}")
    log.info(f"{'='*50}")

    # 1. Google News
    try:
        result.google_news = scrape_google_news(ticker, company_name)
    except Exception as e:
        result.errors.append(f"Google News: {e}")
        log.error(f"[Google News] ERROR: {e}")

    # 2. Yahoo Finance News
    try:
        result.yahoo_news = scrape_yahoo_news(ticker)
    except Exception as e:
        result.errors.append(f"Yahoo News: {e}")
        log.error(f"[Yahoo News] ERROR: {e}")

    # 3. Merge all headlines + compute overall sentiment
    result.all_headlines = result.google_news + result.yahoo_news
    if result.all_headlines:
        scores = [h.sentiment for h in result.all_headlines]
        result.news_sentiment = round(sum(scores) / len(scores), 2)

    # 4. Reddit
    try:
        result.reddit_posts    = scrape_reddit(ticker)
        result.reddit_mentions = len(result.reddit_posts)
        if result.reddit_posts:
            scores = [p.sentiment for p in result.reddit_posts]
            result.reddit_sentiment = round(sum(scores) / len(scores), 2)
    except Exception as e:
        result.errors.append(f"Reddit: {e}")
        log.error(f"[Reddit] ERROR: {e}")

    # 5. StockAnalysis — earnings + financials
    try:
        result.earnings = scrape_stock_analysis(ticker, current_price)
    except Exception as e:
        result.errors.append(f"StockAnalysis: {e}")
        log.error(f"[StockAnalysis] ERROR: {e}")

    # 6. Unusual Whales — options flow
    try:
        result.options_flow = scrape_unusual_whales(ticker)
    except Exception as e:
        result.errors.append(f"Unusual Whales: {e}")
        log.error(f"[Unusual Whales] ERROR: {e}")

    # Summary
    log.info(f"\n{'='*50}")
    log.info(f"  SCRAPER COMPLETE - {ticker}")
    log.info(f"  Headlines:  {len(result.all_headlines)}")
    log.info(f"  Reddit:     {result.reddit_mentions} posts")
    log.info(f"  Sentiment:  news={result.news_sentiment:+.2f}, "
             f"reddit={result.reddit_sentiment:+.2f}")
    log.info(f"  Earnings:   {result.earnings.next_earnings_date if result.earnings else 'N/A'}")
    log.info(f"  Options:    {result.options_flow.signal if result.options_flow else 'N/A'}")
    if result.errors:
        log.warning(f"  Errors:     {len(result.errors)}")
    log.info(f"{'='*50}\n")

    return result


def result_to_dict(r: ScraperResult) -> dict:
    """Serialize ScraperResult for logging or passing to LLM."""
    return {
        "ticker":    r.ticker,
        "timestamp": r.timestamp.isoformat(),

        "news": {
            "total_headlines": len(r.all_headlines),
            "sentiment":       r.news_sentiment,
            "top_headlines":   [
                {"source": h.source, "headline": h.headline, "sentiment": h.sentiment}
                for h in r.all_headlines[:5]
            ],
        },

        "reddit": {
            "mentions":  r.reddit_mentions,
            "sentiment": r.reddit_sentiment,
            "top_posts": [
                {"sub": p.subreddit, "title": p.title,
                 "score": p.score, "sentiment": p.sentiment}
                for p in sorted(r.reddit_posts, key=lambda x: x.score, reverse=True)[:3]
            ],
        },

        "earnings": {
            "next_date":    r.earnings.next_earnings_date if r.earnings else None,
            "days_until":   r.earnings.days_until         if r.earnings else None,
            "too_close":    r.earnings.too_close          if r.earnings else False,
            "eps_estimate": r.earnings.eps_estimate       if r.earnings else None,
            "target_price": r.earnings.analyst_target     if r.earnings else None,
            "upside_pct":   r.earnings.upside_pct         if r.earnings else None,
            "pe_ratio":     r.earnings.pe_ratio           if r.earnings else None,
            "market_cap":   r.earnings.market_cap         if r.earnings else None,
        },

        "options_flow": {
            "signal":        r.options_flow.signal        if r.options_flow else "NEUTRAL",
            "put_call_ratio": r.options_flow.put_call_ratio if r.options_flow else None,
            "top_calls":     r.options_flow.top_calls[:3] if r.options_flow else [],
            "top_puts":      r.options_flow.top_puts[:3]  if r.options_flow else [],
        },

        "errors": r.errors,
    }


# ─────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO)

    ticker  = "AAPL"
    company = "Apple"
    price   = 225.0

    result = run_all_scrapers(ticker, company_name=company, current_price=price)

    print(json.dumps(result_to_dict(result), indent=2))
