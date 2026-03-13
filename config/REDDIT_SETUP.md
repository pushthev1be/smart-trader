# Reddit App Setup Guide

## Step-by-Step: Creating Your Reddit Script App

### Prerequisites
- Reddit account (create at https://reddit.com if needed)
- Reddit username ready

### Step 1: Navigate to App Registration
1. Go to https://reddit.com/prefs/apps
2. Scroll to bottom: "**Developed applications**"
3. Click **"Create an app"** or **"Create another app"**

### Step 2: Fill Application Form

Use these exact values for `smartTrader`:

| Field | Value |
|-------|-------|
| **name** | `script` |
| **description** | `data pipeline` |
| **app type** | ✓ **script** (select this option - personal use) |
| **about url** | (leave blank) |
| **permissions** | (default) |
| **redirect uri** | `http://localhost:8080` |

### Step 3: Create & Get Credentials

After clicking **"create app"**, you'll see:

```
Name: script
App type: script

id: abc123xyz789      ← This is YOUR CLIENT_ID
secret: 9xyz123abc   ← This is YOUR CLIENT_SECRET
redirect uri: http://localhost:8080
```

### Step 4: Update .env File

Open `c:\Users\PUSH\smartTrader\.env` and replace:

```dotenv
REDDIT_CLIENT_ID=abc123xyz789        # Paste your Client ID
REDDIT_SECRET=9xyz123abc             # Paste your Secret  
REDDIT_USER=your_reddit_username     # Enter your Reddit username
```

### Example (with fake credentials):
```dotenv
REDDIT_CLIENT_ID=d4J5mK8pQr2xL9
REDDIT_SECRET=aB3cD5eF7gH9iJ1kL3mN5oPq7rS9tU
REDDIT_USER=john_trader
```

### Verification

Run this to test your credentials:
```bash
python -c "from src.data_pipeline import fetch_reddit_sentiment; print(fetch_reddit_sentiment('AAPL'))"
```

If working, you'll see Reddit mentions returned. If you see "WARNING: No credentials, skipping" — double-check your .env values.

---

## API Limits

| API | Limit | Cost |
|-----|-------|------|
| **NewsAPI** | 100 req/day | Free tier ✓ |
| **Reddit** | ~60 req/min | Free tier ✓ |
| **yfinance** | Unlimited | Free ✓ |
| **ForexFactory** | ~1 req/min (scrape) | Free ✓ |

---

## Security Best Practices

1. **Never commit `.env` to git** — it's in `.gitignore`
2. **Don't share `.env` file** — contains API credentials  
3. **Regenerate secrets if leaked** — manage at reddit.com/prefs/apps
4. **Rotate NewsAPI key periodically** — at newsapi.org dashboard

---

## Troubleshooting

### "No credentials, skipping" on Reddit
**Problem:** Values still say `your_reddit_client_id`
**Solution:** Copy actual Client ID from reddit.com/prefs/apps

### Module import errors
**Problem:** `.env` file not found
**Solution:** Ensure `.env` exists in `smartTrader/` root (not in `src/`)

### Reddit Rate Limited
**Problem:** HTTP 429 errors
**Solution:** Wait 60 seconds, then retry (built-in to PRAW)

---

Generated: March 2026
