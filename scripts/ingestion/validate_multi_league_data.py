"""
Quick database validation script for multi-league ingestion
"""

import asyncio
from backend.database import AsyncSessionLocal
from sqlalchemy import select, func
from backend.database import Match, Team

async def check_data():
    async with AsyncSessionLocal() as db:
        # Count matches by league
        result = await db.execute(
            select(Match.league_id, func.count(Match.id))
            .group_by(Match.league_id)
            .order_by(Match.league_id)
        )
        
        print("\n" + "="*50)
        print("MATCHES BY LEAGUE")
        print("="*50)
        league_names = {
            39: "Premier League",
            140: "La Liga",
            78: "Bundesliga",
            135: "Serie A",
            61: "Ligue 1",
            2: "Champions League",
            None: "Unknown/Legacy"
        }
        
        total = 0
        for league_id, count in result.all():
            print(f"{league_names.get(league_id, 'Unknown')}: {count} matches")
            total += count
        print(f"\nTOTAL: {total} matches")
        
        # Count teams
        result = await db.execute(select(func.count(func.distinct(Team.id))))
        team_count = result.scalar()
        print(f"\nTOTAL TEAMS: {team_count}")
        
        # Sample some teams from each league
        print("\n" + "="*50)
        print("SAMPLE TEAMS (first 5 per league)")
        print("="*50)
        
        for league_id, league_name in [(39, "Premier League"), (140, "La Liga"), (78, "Bundesliga")]:
            result = await db.execute(
                select(Team.name)
                .join(Match, (Match.home_team_id == Team.id) | (Match.away_team_id == Team.id))
                .where(Match.league_id == league_id)
                .distinct()
                .limit(5)
            )
            teams = [row[0] for row in result.all()]
            print(f"\n{league_name}:")
            for team in teams:
                print(f"  - {team}")

asyncio.run(check_data())
