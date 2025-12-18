import asyncio
import json
import logging
import os
import aiohttp
import redis.asyncio as redis
from dotenv import load_dotenv

load_dotenv()

# Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
ODDS_API_URL = os.getenv("ODDS_API_URL", "https://api.the-odds-api.com/v4/sports/soccer_epl/odds") # Example
API_KEY = os.getenv("ODDS_API_KEY", "your_api_key")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "60"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ingester")

class OddsIngester:
    def __init__(self):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.session = None

    async def start(self):
        logger.info("Starting Odds Ingester Service...")
        self.session = aiohttp.ClientSession()
        try:
            while True:
                await self.fetch_and_publish()
                await asyncio.sleep(POLL_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Ingester service stopping...")
        finally:
            await self.cleanup()

    async def cleanup(self):
        if self.session:
            await self.session.close()
        await self.redis.close()
        logger.info("Cleanup complete.")

    async def fetch_and_publish(self):
        try:
            # Mocking the call structure for now if no API key
            # In production, use actual params
            # params = {"apiKey": API_KEY, "regions": "uk", "markets": "h2h"}
            # async with self.session.get(ODDS_API_URL, params=params) as response:
            #     data = await response.json()
            
            # For prototype: Simulate data
            data = self.simulate_live_odds()
            
            # Push to Redis Stream
            # Stream Key: 'odds_stream'
            await self.redis.xadd("odds_stream", {"data": json.dumps(data)})
            logger.info(f"Published {len(data)} match updates to Redis 'odds_stream'")
            
        except Exception as e:
            logger.error(f"Error fetching/publishing odds: {e}")

    def simulate_live_odds(self):
        # Return dummy structure matching odds api
        import random
        matches = []
        for i in range(5): # 5 active matches
            matches.append({
                "id": f"match_{i}",
                "sport_key": "soccer_epl",
                "home_team": f"Team Home {i}",
                "away_team": f"Team Away {i}",
                "bookmakers": [{
                    "key": "bet365",
                    "markets": [{
                        "key": "h2h",
                        "outcomes": [
                            {"name": f"Team Home {i}", "price": round(random.uniform(1.5, 3.5), 2)},
                            {"name": f"Team Away {i}", "price": round(random.uniform(1.5, 3.5), 2)},
                            {"name": "Draw", "price": round(random.uniform(2.8, 3.8), 2)}
                        ]
                    }]
                }]
            })
        return matches

if __name__ == "__main__":
    service = OddsIngester()
    try:
        asyncio.run(service.start())
    except KeyboardInterrupt:
        pass
