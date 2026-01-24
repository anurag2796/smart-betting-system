"""
Create sample upcoming matches for all 6 leagues for testing/demonstration.
Since leagues are on winter break, we'll create synthetic upcoming matches.
"""

import asyncio
from datetime import datetime, timedelta
from backend.database import AsyncSessionLocal, Match, Team, Odds
from sqlalchemy import select

# Sample matches for each league
SAMPLE_MATCHES = {
    39: [  # Premier League
        ("Arsenal", "Liverpool", datetime.now() + timedelta(days=1, hours=15)),
        ("Man City", "Chelsea", datetime.now() + timedelta(days=2, hours=14)),
        ("Man United", "Tottenham", datetime.now() + timedelta(days=3, hours=16)),
    ],
    140: [  # La Liga
        ("Real Madrid", "Barcelona", datetime.now() + timedelta(days=1, hours=20)),
        ("Atletico Madrid", "Sevilla", datetime.now() + timedelta(days=2, hours=18)),
    ],
    78: [  # Bundesliga
        ("Bayern Munich", "Borussia Dortmund", datetime.now() + timedelta(days=2, hours=17)),
        ("RB Leipzig", "Bayer Leverkusen", datetime.now() + timedelta(days=3, hours=14)),
    ],
    135: [  # Serie A
        ("Juventus", "Inter Milan", datetime.now() + timedelta(days=1, hours=19)),
        ("AC Milan", "Napoli", datetime.now() + timedelta(days=3, hours=19)),
    ],
    61: [  # Ligue 1
        ("Paris Saint-Germain", "Marseille", datetime.now() + timedelta(days=2, hours=20)),
        ("Lyon", "Monaco", datetime.now() + timedelta(days=3, hours=18)),
    ],
    2: [  # Champions League
        ("Real Madrid", "Man City", datetime.now() + timedelta(days=4, hours=20)),
    ]
}


async def get_or_create_team(db, team_name: str):
    """Get or create a team"""
    result = await db.execute(select(Team).where(Team.name == team_name))
    team = result.scalars().first()
    
    if not team:
        team = Team(name=team_name)
        db.add(team)
        await db.flush()
    
    return team


async def create_sample_matches():
    """Create sample upcoming matches with odds"""
    print("\n" + "="*70)
    print("🎭 CREATING SAMPLE UPCOMING MATCHES")
    print("="*70 + "\n")
    
    total_created = 0
    
    async with AsyncSessionLocal() as db:
        for league_id, matches in SAMPLE_MATCHES.items():
            for home_name, away_name, match_date in matches:
                # Get teams
                home_team = await get_or_create_team(db, home_name)
                away_team = await get_or_create_team(db, away_name)
                
                # Check if match exists
                result = await db.execute(
                    select(Match).where(
                        Match.home_team_id == home_team.id,
                        Match.away_team_id == away_team.id,
                        Match.date == match_date,
                        Match.league_id == league_id
                    )
                )
                existing = result.scalars().first()
                
                if existing:
                    print(f"   Already exists: {home_name} vs {away_name}")
                    continue
                
                # Create match
                match = Match(
                    date=match_date,
                    league_id=league_id,
                    home_team_id=home_team.id,
                    away_team_id=away_team.id,
                    home_score=None,
                    away_score=None,
                    full_time_result=None
                )
                db.add(match)
                await db.flush()
                
                # Create odds for the match
                odds = Odds(
                    match_id=match.id,
                    home_win=round(1.5 + (hash(home_name) % 150) / 100, 2),  # Pseudo-random odds
                    draw=round(3.0 + (hash(home_name + away_name) % 80) / 100, 2),
                    away_win=round(2.5 + (hash(away_name) % 150) / 100, 2)
                )
                db.add(odds)
                
                total_created += 1
                print(f"   ✅ Created: {home_name} vs {away_name} (League {league_id})")
        
        await db.commit()
    
    print("\n" + "="*70)
    print(f"✅ SAMPLE DATA CREATED")
    print(f"   Total matches: {total_created}")
    print("="*70 + "\n")
    print("🎉 You can now see these matches in the frontend!")
    print("   Open http://localhost:5173 → Upcoming Matches")
    print("   Use the league filter to see matches from different leagues")


if __name__ == "__main__":
    asyncio.run(create_sample_matches())
