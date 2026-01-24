
import asyncio
from backend.database import engine
from sqlalchemy import text

async def migrate():
    async with engine.begin() as conn:
        try:
            print("Attempting to add 'settled_at' column to 'bets' table...")
            await conn.execute(text("ALTER TABLE bets ADD COLUMN settled_at TIMESTAMP WITHOUT TIME ZONE"))
            print("Success: Column added.")
        except Exception as e:
            print(f"Migration failed (Column likely exists): {e}")

if __name__ == "__main__":
    asyncio.run(migrate())
