import asyncio
import json
import logging
import os
import redis.asyncio as redis
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.database import AsyncSessionLocal, Wallet, Bet, Match

# Note: We need to ensure backend module is in pythonpath usually
# For this script run, we might need to adjust path or run as module

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("execution")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

class ExecutionService:
    def __init__(self):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.pubsub = self.redis.pubsub()

    async def start(self):
        logger.info("Starting Execution Service...")
        await self.pubsub.subscribe("bet_signals")
        
        try:
            async for message in self.pubsub.listen():
                if message["type"] == "message":
                    await self.process_signal(message["data"])
        except asyncio.CancelledError:
            logger.info("Execution service stopping...")
        finally:
            await self.cleanup()

    async def cleanup(self):
        await self.redis.close()

    async def process_signal(self, payload):
        try:
            data = json.loads(payload)
            logger.info(f"Received signal: {data}")
            
            async with AsyncSessionLocal() as session:
                # 1. Get Wallet
                # Bets are saved as source "System", so they are staked from the System wallet.
                result = await session.execute(select(Wallet).where(Wallet.owner == "System"))
                wallet = result.scalars().first()
                if not wallet:
                    logger.warning("No wallet found. Creating default.")
                    wallet = Wallet(balance=1000.0, owner="System")
                    session.add(wallet)
                    await session.commit() # Commit to get ID/save

                # 2. Calculate Stake (Kelly)
                bankroll = wallet.balance
                odds = data["odds"]
                prob = data["model_prob"]
                
                stake = self.calculate_kelly(bankroll, prob, odds)
                
                if stake <= 0:
                    logger.info("Calculated stake is 0. Skipping.")
                    return

                # 3. Place Bet (Mock API Call)
                # placed_success = await place_bet_api(stake, data)
                placed_success = True # Mock
                
                if placed_success:
                    # 4. Update DB
                    wallet.balance -= stake
                    new_bet = Bet(
                        # match_id is string in our signal but int in DB? 
                        # We might need to map it or create the match record if it doesn't exist.
                        # For now, let's assume we skip foreign key constraint or we handle it.
                        # Since this is a prototype, I'll mock match_id or try to find it.
                        # Ideally Ingester should have saved Match to DB.
                        # Let's just log it for now if we can't link it easily without Match ID sync.
                        bet_type=data["selection"], # This assumes selection is 'H', 'D', 'A' or similar. 
                                                    # In signal it is team name. Need mapping. 
                        stake=stake,
                        odds_taken=odds,
                        status="PENDING",
                        profit=0.0
                    )
                    # Note: We can't save to DB easily if match_id is required and we don't have it.
                    # We would need to look up Match by team names/date.
                    # For this implementation step, let's just Log it clearly.
                    
                    logger.info(f"PLACING BET: Stake {stake:.2f} on {data['selection']} @ {odds}")
                    session.add(new_bet) # Will fail if match_id is null and schema requires it
                    # await session.commit() 
                    
        except Exception as e:
            logger.error(f"Error processing signal: {e}")

    def calculate_kelly(self, bankroll, prob, odds, fraction=0.25):
        if odds <= 1: return 0.0
        b = odds - 1
        q = 1 - prob
        f_star = (b * prob - q) / b
        
        if f_star <= 0: return 0.0
        
        # Max cap 2.5% of bankroll per bet for safety
        safe_stake = min(f_star * fraction, 0.025)
        return bankroll * safe_stake

if __name__ == "__main__":
    service = ExecutionService()
    try:
        asyncio.run(service.start())
    except KeyboardInterrupt:
        pass
