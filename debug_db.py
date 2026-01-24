
import asyncio
import sys
import os

sys.path.append(os.getcwd())

from backend.database import AsyncSessionLocal, Wallet
from sqlalchemy import select

async def main():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Wallet))
        wallets = result.scalars().all()
        print(f"Found {len(wallets)} wallets:")
        for w in wallets:
            print(f"ID: {w.id}, Balance: {w.balance}, Owner: {getattr(w, 'owner', 'MISSING')}")

if __name__ == "__main__":
    asyncio.run(main())
