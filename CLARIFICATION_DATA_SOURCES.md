# Data Sources Clarification

## What We Currently Have

### Football-Data.co.uk CSVs ✅
**Downloaded:** 50 files (10 years, 5 leagues)  
**Contains:**
- Match results (home/away scores)
- Betting odds (multiple bookmakers)
- Basic match stats (shots, corners for some seasons)
- Referee names
- Match dates

**What it DOESN'T have:**
- Individual player statistics
- Player ratings
- Player lineups
- Injury information

### Our Database ✅
**18,390 matches** with:
- Team-level aggregates (recent form, attack strength)
- Match results and odds
- Squad values (we added manually/estimated)

---

## Player-Level Data - NOT INCLUDED YET

**To get player data, we would need:**

### Option 1: API-Football (Paid - $30/month)
- Player statistics per match
- Lineups
- Player ratings
- Injuries/suspensions
- **We decided to skip this for now**

### Option 2: Manual Data Entry (Free but time-consuming)
- Manually track key injuries each week (5 min)
- Simple boolean: key_player_out (yes/no)
- **This is what we planned for injuries**

### Option 3: One-Time Squad Scraping (Free but limited)
- Scrape Transfermarkt for squad compositions
- Get squad ages, values, nationalities
- Static data (doesn't update weekly)
- **This is what we can do for squad info**

---

## What We're Actually Using

### Advanced Features from Match Data ✅
**Source:** Our own 18K match database  
**Features:**
- Head-to-head history between teams
- Home/away form splits
- Rest days since last match
- Win/loss streaks
- Goal scoring trends

**Cost:** $0 (just processing existing data)  
**Player data needed:** None (team-level only)

### Squad Values
**Source:** Hardcoded estimates + one-time scraping  
**Not per-player, but per-squad:**
- Total squad market value
- Average squad age

---

## Summary

**Current approach: NO individual player data**

We're using:
1. Match-level data (team results, odds)
2. Team aggregates (form, strength)
3. Squad-level values (total, not per player)

**This is sufficient for now!** Player-level data would help but requires:
- Paid APIs ($30-150/month), OR
- Significant manual work (data entry), OR
- Complex scraping (fragile, time-consuming)

**Decision:** Focus on maximizing team-level features first. Add player data only if we hit 52%+ win rate and need to optimize further.

---

**Next:** Integrate advanced features (H2H, form splits, rest, streaks) into model.
