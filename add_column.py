
import asyncio
from backend.database import engine
from sqlalchemy import text

async def add_referee_column():
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS referee VARCHAR"))
            print("✅ Successfully added 'referee' column to matches table")
        except Exception as e:
            print(f"❌ Error adding column: {e}")

if __name__ == "__main__":
    asyncio.run(add_referee_column())
