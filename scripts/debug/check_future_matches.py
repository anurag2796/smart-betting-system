
import asyncio
from backend.database import AsyncSessionLocal, Match
from sqlalchemy import select
from datetime import datetime

async def check():
    async with AsyncSessionLocal() as s:
        now = datetime.utcnow()
        print(f"Current UTC time: {now}")
        
        # Check future
        res = await s.execute(select(Match).where(Match.date > now).order_by(Match.date).limit(5))
        future = res.scalars().all()
        print(f"Future matches found: {len(future)}")
        for m in future:
            print(f" - {m.date}: Match ID {m.id}")

        # Check latest
        res_last = await s.execute(select(Match).order_by(Match.date.desc()).limit(1))
        last = res_last.scalars().first()
        if last:
            print(f"Latest match in DB: {last.date}")

if __name__ == "__main__":
    asyncio.run(check())
