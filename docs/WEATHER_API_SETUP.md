# Real Weather API Setup Guide

## Step 1: Sign Up for Visual Crossing Weather API

1. Go to: https://www.visualcrossing.com/sign-up
2. Create a free account
3. Verify your email
4. Go to your account dashboard
5. Copy your API key

**Free Tier:**
- 1000 API calls per day
- Unlimited historical data access
- Global coverage

## Step 2: Configure Environment

1. Copy your API key
2. Edit `.env` file (create from `.env.example` if needed):

```bash
# Add this to .env
VISUAL_CROSSING_API_KEY=YOUR_ACTUAL_API_KEY_HERE
WEATHER_API_DAILY_LIMIT=1000
```

3. Install required package (if not already installed):
```bash
pip install python-dotenv requests
```

## Step 3: Verify Setup

Test the API connection:
```bash
python3 scripts/enrichment/add_real_weather.py --limit 5
```

This will process 5 matches as a test.

**Expected Output:**
```
🌦️  REAL WEATHER DATA ENRICHMENT
✅ [1/5] Match 123: 15.2°C, 0.0mm rain
✅ [2/5] Match 124: 18.5°C, 2.3mm rain
...
📈 ENRICHMENT COMPLETE
✅ Enriched: 5 matches
```

## Step 4: Batch Processing Options

### Option A: Free Tier (1000/day for 16 days)

Run daily:
```bash
python3 scripts/enrichment/add_real_weather.py --limit 1000
```

**Progress Tracking:**
The script automatically:
- Saves progress to `logs/weather_enrichment_progress.json`
- Skips already processed matches
- Respects daily limit

### Option B: Paid Processing (All at once)

1. Upgrade to paid plan ($0.0001 per record)
2. Increase limit in `.env`:
   ```bash
   WEATHER_API_DAILY_LIMIT=20000
   ```
3. Run:
   ```bash
   python3 scripts/enrichment/add_real_weather.py
   ```

**Cost for 16K matches:** ~$1.60

## Step 5: Automate (Optional)

Add to crontab to run daily:
```bash
# Edit crontab
crontab -e

# Add this line (runs at 3 AM daily)
0 3 * * * cd /path/to/smart_bets && python3 scripts/enrichment/add_real_weather.py
```

## Step 6: Verify Data Quality

Check enriched data:
```bash
sqlite3 data/smart_bets.db "
SELECT 
    COUNT(*) as total,
    COUNT(match_temperature) as with_weather,
    AVG(match_temperature) as avg_temp,
    AVG(match_precipitation) as avg_rain
FROM matches;
"
```

**Expected:**
```
total   | with_weather | avg_temp | avg_rain
16000   | 16000        | 12.5     | 1.8
```

## Troubleshooting

### Error: "VISUAL_CROSSING_API_KEY not set"
- Make sure `.env` file exists in project root
- Verify the variable name is exactly: `VISUAL_CROSSING_API_KEY`
- Restart your terminal/IDE after editing `.env`

### Error: "Rate limit reached"
- You've hit your daily limit (1000 for free tier)
- Wait until tomorrow, or upgrade to paid plan
- Check `logs/weather_enrichment_progress.json` for current count

### Error: "No stadium data"
- Some matches missing home stadium info
- Run: `python3 scripts/setup/seed_stadiums.py` first
- Or expand stadium database for more leagues

### Missing Weather Data
- Some historical dates might not have data
- Visual Crossing has excellent coverage, but gaps exist for:
  - Very old matches (pre-1970)
  - Remote locations
- These will be marked as failed in the logs

## Resume After Interruption

The script automatically resumes from where it left off:
```bash
# Just run again, it picks up where it stopped
python3 scripts/enrichment/add_real_weather.py
```

Progress is saved every 50 matches.

## Cost Calculator

| Matches | Free (days) | Paid (cost) |
|---------|-------------|-------------|
| 1,000   | 1 day       | $0.10       |
| 5,000   | 5 days      | $0.50       |
| 10,000  | 10 days     | $1.00       |
| 16,000  | 16 days     | $1.60       |
| 50,000  | 50 days     | $5.00       |

## Next Steps After Enrichment

1. **Recalculate Travel Features:**
   ```bash
   python3 scripts/enrichment/calculate_travel.py
   ```

2. **Retrain Model:**
   ```bash
   python3 scripts/maintenance/auto_retrain.py
   ```

3. **Validate Improvement:**
   ```bash
   python3 scripts/analysis/compare_models_backtest.py
   ```

## Support

- Visual Crossing Docs: https://www.visualcrossing.com/resources/documentation/weather-api/
- Visual Crossing Support: support@visualcrossing.com
