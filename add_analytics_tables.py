
from backend.database import engine, Base
import asyncio
from sqlalchemy import text

async def migrate_analytics():
    async with engine.begin() as conn:
        print("🔄 Creating analytics tables...")
        await conn.run_sync(Base.metadata.create_all)
        print("✅ Tables created (if they didn't exist).")

if __name__ == "__main__":
    asyncio.run(migrate_analytics())
