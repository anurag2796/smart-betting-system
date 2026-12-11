import asyncio
from datetime import datetime
import json
import logging
import os
import redis.asyncio as redis
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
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

                # 3. Link the signal to one of our matches. A bet that points at no match could never settle,
                # so a signal we cannot link is dropped before any money moves.
                match = await self._find_match(session, data.get("match_id"))
                bet_type = self._outcome_code(match, data.get("selection"))
                if match is None or bet_type is None or match.full_time_result is not None \
                        or match.date <= datetime.utcnow():
                    logger.warning(f"Signal is not for an open fixture/known outcome, skipping: {data}")
                    return

                # 4. Take the stake and save the bet in one transaction (virtual money only)
                wallet.balance -= stake
                session.add(Bet(
                    match_id=match.id,
                    bet_type=bet_type,
                    stake=stake,
                    odds_taken=odds,
                    status="PENDING",
                    source="System",
                    profit=0.0,
                ))
                await session.commit()
                logger.info(f"PLACED BET: Stake {stake:.2f} on {data['selection']} @ {odds}")

        except Exception as e:
            logger.error(f"Error processing signal: {e}")

    @staticmethod
    async def _find_match(session, match_id):
        try:
            match_id = int(match_id)
        except (TypeError, ValueError):
            return None
        result = await session.execute(
            select(Match).options(selectinload(Match.home_team), selectinload(Match.away_team))
            .where(Match.id == match_id))
        return result.scalars().first()

    @staticmethod
    def _outcome_code(match, selection):
        """'H', 'D' or 'A' for a signal selection given as a code or as a team name."""
        if match is None:
            return None
        if selection in ("H", "D", "A"):
            return selection
        if selection == "Draw":
            return "D"
        if match.home_team is not None and selection == match.home_team.name:
            return "H"
        if match.away_team is not None and selection == match.away_team.name:
            return "A"
        return None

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
