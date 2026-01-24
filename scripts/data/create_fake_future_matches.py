import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))import asyncio
from backend.database import AsyncSessionLocal, Match, Team, Odds
from sqlalchemy import select
from datetime import datetime, timedelta
import random

async def create_future_matches():
    async with AsyncSessionLocal() as session:
        # Get all teams
        res = await session.execute(select(Team))
        teams = res.scalars().all()
        
        if len(teams) < 2:
            print("Not enough teams to create matches.")
            return

        print(f"Found {len(teams)} teams. Generating matches...")
        
        # English teams (League ID 39)
        # We don't have league_id on Team model in my previous view, but Match has it.
        # Let's just pick random pairs.
        
        start_date = datetime.utcnow() + timedelta(hours=1) # Start 1 hour from now
        
        created_count = 0
        
        for i in range(20): # Create 20 matches over next 3 days
            home = random.choice(teams)
            away = random.choice(teams)
            while away.id == home.id:
                away = random.choice(teams)
            
            match_date = start_date + timedelta(hours=random.randint(1, 72))
            
            # Create Match
            match = Match(
                home_team_id=home.id,
                away_team_id=away.id,
                date=match_date,
                league_id=39, # Assume PL for demo
                home_recent_points=random.randint(0, 15),
                away_recent_points=random.randint(0, 15),
                home_attack_strength=random.uniform(0.8, 1.5),
                away_attack_strength=random.uniform(0.8, 1.5),
                home_goals_scored=random.uniform(1.0, 2.5),
                away_goals_scored=random.uniform(0.8, 2.0),
                home_goals_conceded=random.uniform(0.5, 1.5),
                away_goals_conceded=random.uniform(0.8, 2.0),
            )
            session.add(match)
            await session.flush()
            
            # Create Odds
            # Random odds with some margin
            prob_h = random.uniform(0.3, 0.6)
            prob_d = random.uniform(0.2, 0.3)
            prob_a = 1.0 - prob_h - prob_d
            
            margin = 1.05
            odds = Odds(
                match_id=match.id,
                bookmaker="DemoBook",
                home_win=round(1/(prob_h * margin), 2),
                draw=round(1/(prob_d * margin), 2),
                away_win=round(1/(prob_a * margin), 2),
                updated_at=datetime.utcnow()
            )
            session.add(odds)
            created_count += 1
            
        await session.commit()
        print(f"✅ Successfully created {created_count} future matches.")

if __name__ == "__main__":
    asyncio.run(create_future_matches())
