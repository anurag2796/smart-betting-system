
import soccerdata as sd
import logging

# Configure logging to see what's happening
logging.basicConfig(level=logging.INFO)

def test_sofascore():
    try:
        # Initialize for Premier League 23/24
        fotmob = sd.FotMob(leagues=['ENG-Premier League'], seasons=['2324'])
        print("✅ Initialized FotMob.")
        
        # Read schedule to find a match
        print("📅 Fetching schedule...")
        schedule = fotmob.read_schedule()
        print(f"✅ Schedule fetched. {len(schedule)} matches found.")
        print(schedule.head())
        
        # Try to fetch player match stats
        print("📊 Fetching player match stats...")
        # FotMob might use different method name?
        # Check dir(fotmob) if needed.
        # But read_player_match_stats is standard in soccerdata.
        stats = fotmob.read_player_match_stats(match_id=schedule.index[0])
        print("✅ Stats fetched.")
        print(stats.head())
        
    except Exception as e:
        print(f"❌ Error: {e}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_sofascore()
