
import asyncio
from backend.database import engine
from sqlalchemy import text

async def add_player_rating_columns():
    async with engine.begin() as conn:
        try:
            columns = [
                "home_avg_rating", "away_avg_rating",
                "home_top_player_rating", "away_top_player_rating",
                "home_gk_rating", "away_gk_rating"
            ]
            for col in columns:
                await conn.execute(text(f"ALTER TABLE matches ADD COLUMN IF NOT EXISTS {col} FLOAT"))
                print(f"✅ Added column: {col}")
            
            print("✅ Successfully added all player rating columns")
        except Exception as e:
            print(f"❌ Error adding columns: {e}")

if __name__ == "__main__":
    asyncio.run(add_player_rating_columns())
