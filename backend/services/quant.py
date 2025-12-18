import asyncio
import json
import logging
import os
import redis.asyncio as redis
import polars as pl
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
MODEL_PATH = os.getenv("MODEL_PATH", "model.json") # XGBoost model

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("quant_engine")

class QuantEngine:
    def __init__(self):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.last_id = "$" # Start reading from new messages
        # Load model here (e.g. xgb.Booster)
        # self.model = xgb.Booster()
        # self.model.load_model(MODEL_PATH)

    async def start(self):
        logger.info("Starting Quant Engine Service...")
        # Create consumer group if not exists? For now, simple xread
        try:
            while True:
                await self.process_stream()
        except asyncio.CancelledError:
            logger.info("Quant Engine stopping...")
        finally:
            await self.cleanup()

    async def cleanup(self):
        await self.redis.close()

    async def process_stream(self):
        # Read from stream
        # block=0 means wait indefinitely for new messages
        streams = await self.redis.xread({"odds_stream": self.last_id}, count=1, block=5000)
        
        if not streams:
            return

        for stream_name, messages in streams:
            for message_id, data in messages:
                self.last_id = message_id
                await self.analyze_market(data)

    async def analyze_market(self, payload):
        try:
            raw_data = payload.get("data")
            if not raw_data:
                return

            matches = json.loads(raw_data)
            logger.info(f"Analyzing {len(matches)} matches...")

            # Convert to Polars for feature engineering
            df = pl.DataFrame(matches)
            
            # --- Feature Engineering Stub ---
            # In reality: Join with historical stats, calc rolling averages
            # For now: Just pass through
            # --------------------------------

            for match in matches:
                # 1. Feature Extraction
                # features = extract_features(match)
                
                # 2. Inference
                # prob = self.model.predict(features)
                # Mock inference:
                import random
                home_prob = random.uniform(0.3, 0.6) # Dummy
                
                # 3. Value Check
                home_odds = 2.0 # simplified lookup
                try:
                    # Find home odds
                    outcomes = match["bookmakers"][0]["markets"][0]["outcomes"]
                    home_outcome = next((o for o in outcomes if o["name"] == match["home_team"]), None)
                    if home_outcome:
                        home_odds = home_outcome["price"]
                except:
                    pass

                # 4. Generate Signal
                # EV = (Prob * Odds) - 1
                ev = (home_prob * home_odds) - 1
                
                if ev > 0.05: # 5% Edge
                    signal = {
                        "match_id": match["id"],
                        "selection": match["home_team"],
                        "odds": home_odds,
                        "model_prob": home_prob,
                        "edge": ev,
                        "timestamp": "Now"
                    }
                    
                    # Publish to Execution Service
                    await self.redis.publish("bet_signals", json.dumps(signal))
                    logger.info(f"Signal Found: {signal}")

        except Exception as e:
            logger.error(f"Error in analysis: {e}")

if __name__ == "__main__":
    engine = QuantEngine()
    try:
        asyncio.run(engine.start())
    except KeyboardInterrupt:
        pass
