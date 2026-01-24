
import asyncio
from backend.database import engine
from sqlalchemy import text

async def add_league_id_column():
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS league_id INTEGER"))
            await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_matches_league_id ON matches (league_id)"))
            print("✅ Successfully added 'league_id' column to matches table")
        except Exception as e:
            print(f"❌ Error adding column: {e}")

if __name__ == "__main__":
    asyncio.run(add_league_id_column())
