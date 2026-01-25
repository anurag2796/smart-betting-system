# How to Get API-Football Key

## Option 1: Free Tier (Recommended for Testing)
1. Go to: https://www.api-football.com/
2. Click "Get Started" or "Pricing"
3. Sign up for FREE tier
4. Verify your email
5. Go to Dashboard → API Keys
6. Copy your key

**Free Tier Limits:**
- 100 requests/day
- Access to all leagues
- Historical data available

**Good for:** Testing, small datasets, daily updates

## Option 2: RapidAPI (Alternative Host)
1. Go to: https://rapidapi.com/api-sports/api/api-football
2. Sign up for RapidAPI account
3. Subscribe to FREE plan
4. Copy your RapidAPI key

**Same API, different host.**

## Add Key to Project

```bash
# Edit .env file
echo "API_FOOTBALL_KEY=your_actual_key_here" >> .env
```

## Quick Start: Download Historical Data

Once you have the key, run:

```bash
# Download recent season (2024-25)
python3 scripts/setup/download_historical_data.py --season 2024

# Download multiple seasons
python3 scripts/setup/download_historical_data.py --seasons 2020 2021 2022 2023 2024
```

## Alternative: Use Free CSV Data (No API Needed)

If you don't want to use an API, you can use free CSV data from:
- **football-data.co.uk**: Historical CSV files (2000-present)
- URL: https://www.football-data.co.uk/englandm.php

Download and import manually.
