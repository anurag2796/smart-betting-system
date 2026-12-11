
import pytest
from httpx import AsyncClient, ASGITransport
from backend.main import app
from backend.database import AsyncSessionLocal, Wallet, Bet, Match, Odds
from sqlalchemy import select
from datetime import datetime
import asyncio

@pytest.mark.asyncio
async def test_manual_betting_flow():
    # ... (setup code remains same) ...
    # 1. Setup: Ensure we have a match and wallet balance
    async with AsyncSessionLocal() as session:
        # Check wallet
        res = await session.execute(select(Wallet))
        wallet = res.scalars().first()
        if not wallet:
            wallet = Wallet(balance=1000.0)
            session.add(wallet)
        else:
            wallet.balance = 1000.0 # Reset for test
        
        # Create a test match if needed for today/tomorrow
        # (Assuming the DB has matches from the ingestor, but let's be safe)
        # Actually, let's just query one existing match
        res_match = await session.execute(select(Match).limit(1))
        match = res_match.scalars().first()
        
        if match:
            session.add(Odds(match_id=match.id, bookmaker="test", home_win=2.5, draw=3.2, away_win=2.8))
        await session.commit()
        match_id = match.id if match else 99999
        
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 2. Test GET /matches/today
        response = await ac.get("/matches/today")
        assert response.status_code == 200
        matches = response.json()
        assert isinstance(matches, list)
        
        # 3. Test POST /bets/manual
        bet_payload = {
            "match_id": match_id,
            "selection": "H",
            "stake": 10.0,
            "odds": 2.5
        }
        
        # We need a match_id that actually exists if we want foreign key constraints to pass?
        # The app doesn't enforce FK on Pydantic model but DB does.
        # If match is None, this might 500 if DB constraint fails.
        
        if match:
            response = await ac.post("/bets/manual", json=bet_payload)
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "success"
            assert "new_balance" in data
            
            # Verify balance deducted
            assert data["new_balance"] == 990.0
            
            print("Manual bet test passed!")
        else:
            print("Skipping bet placement test - no matches found in DB")

if __name__ == "__main__":
    import sys
    # Run with: pytest test_manual_betting.py
    # But for quick check via run_command:
    try:
        asyncio.run(test_manual_betting_flow())
        print("Test executed successfully.")
    except Exception as e:
        print(f"Test failed: {e}")
        sys.exit(1)
