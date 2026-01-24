# API-Football (RapidAPI) Setup Guide

## Step 1: Sign up for RapidAPI
1. Go to https://rapidapi.com/
2. Click "Sign Up" (top right)
3. Create account (free)

## Step 2: Subscribe to API-Football
1. Go to https://rapidapi.com/api-sports/api/api-football
2. Click "Subscribe to Test" button
3. Select the **Basic plan** (100 requests/day, FREE)
4. Confirm subscription

## Step 3: Get Your API Key
1. After subscribing, you'll see the API dashboard
2. Look for "X-RapidAPI-Key" in the code snippets section
3. Copy your API key (looks like: `abc123def456...`)

## Step 4: Set Environment Variable
Run this command in your terminal:
```bash
export API_FOOTBALL_KEY="your_key_here"
```

Or add to your `~/.zshrc` or `~/.bash_profile`:
```bash
echo 'export API_FOOTBALL_KEY="your_key_here"' >> ~/.zshrc
source ~/.zshrc
```

## Step 5: Verify Setup
```bash
echo $API_FOOTBALL_KEY
```

You should see your key printed.

## Alternative: Use .env file (Local Development)
Create `/Users/anurag/codebase/ml/smart_bets/.env`:
```
ODDS_API_KEY=cc90875268dcbc902dd5b68ee1d599fc
API_FOOTBALL_KEY=your_rapidapi_key_here
DATABASE_URL=postgresql+asyncpg://postgres:Coloreal%401@localhost:5432/smart_bets
```

Then install python-dotenv:
```bash
pip install python-dotenv
```

---

## Rate Limits (Free Tier)
- **API-Football**: 100 requests/day
- **Odds API**: 500 requests/month

This is enough for:
- Daily ingestion of 6 leagues (~50 requests/day)
- Training data collection over several days
- Live odds updates (limited frequency)

## Paid Plans (Optional)
If you need more requests:
- **API-Football Pro**: $9.99/month (10,000 req/day)
- **Odds API Basic**: $30/month (5,000 req/month)
