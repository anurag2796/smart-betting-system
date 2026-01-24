
from backend.database import engine, Base, Match
from sqlalchemy import text
import asyncio

async def migrate():
    async with engine.begin() as conn:
        print("🔄 Adding momentum columns to 'matches' table...")
        try:
            await conn.execute(text("ALTER TABLE matches ADD COLUMN home_momentum_score FLOAT"))
            print("✅ Added home_momentum_score")
        except Exception as e:
            print(f"⚠️ home_momentum_score might already exist: {e}")
            
        try:
            await conn.execute(text("ALTER TABLE matches ADD COLUMN away_momentum_score FLOAT"))
            print("✅ Added away_momentum_score")
        except Exception as e:
            print(f"⚠️ away_momentum_score might already exist: {e}")

if __name__ == "__main__":
    asyncio.run(migrate())
