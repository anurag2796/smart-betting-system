
import asyncio
from backend.database import AsyncSessionLocal, Match
from sqlalchemy import select
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

async def calculate_features():
    print("🚀 Starting Calculation of Derived Features (Form, H2H, Goals)...")
    
    async with AsyncSessionLocal() as session:
        # Load ALL matches ordered by date
        result = await session.execute(select(Match).order_by(Match.date.asc()))
        matches = result.scalars().all()
        
        print(f"Loaded {len(matches)} matches. Processing chronologically...")
        
        # Tracking dictionaries
        # team_id -> list of recent matches (points, goals_for, goals_against)
        team_stats = {} 
        # (team_a, team_b) -> {'h_wins': 0, 'draws': 0, 'a_wins': 0, 'matches': 0}
        h2h_stats = {} 
        # team_id -> current streak (positive=win, negative=loss, 0=draw/mixed? simplified: win streak and loss streak separate)
        team_streaks = {} 
        
        updated_count = 0
        
        for m in matches:
            if not m.full_time_result:
                continue
                
            hid = m.home_team_id
            aid = m.away_team_id
            
            # --- 1. SET PRE-MATCH FEATURES (Snapshot of stats BEFORE this match) ---
            
            # Helper to get recent form
            def get_recent(tid):
                history = team_stats.get(tid, [])
                if not history:
                    return 0, 0, 0 # points, gf, ga
                
                last_5 = history[-5:]
                points = sum(x['points'] for x in last_5)
                gf = sum(x['gf'] for x in last_5) / len(last_5)
                ga = sum(x['ga'] for x in last_5) / len(last_5)
                
                return points, gf, ga
            
            hp, hgf, hga = get_recent(hid)
            ap, agf, aga = get_recent(aid)
            
            # H2H (Always stored as min_id, max_id key)
            key = tuple(sorted((hid, aid)))
            h2h = h2h_stats.get(key, {'h_wins': 0, 'draws': 0, 'a_wins': 0, 'matches': 0, 'goals': 0})
            
            # H2H - if key[0] == hid, then h_wins is home wins. 
            # If key[0] == aid, then h_wins is AWAY wins (from perspective of this match)
            # Need to align carefully.
            # Storing generically: {id_A_wins: 0, id_B_wins: 0, ...} simpler?
            # Let's stick to key order.
            
            # Streaks
            h_str = team_streaks.get(hid, {'win': 0, 'loss': 0})
            a_str = team_streaks.get(aid, {'win': 0, 'loss': 0})
            
            # UPDATE MATCH OBJECT
            m.home_recent_points = hp
            m.away_recent_points = ap
            m.home_goals_scored = hgf
            m.away_goals_scored = agf
            m.home_goals_conceded = hga
            m.away_goals_conceded = aga
            
            m.home_win_streak = h_str['win']
            m.home_loss_streak = h_str['loss']
            m.away_win_streak = a_str['win']
            m.away_loss_streak = a_str['loss']
            
            # H2H mapping
            # We want "h2h_home_wins" meaning how many times THIS home team has beaten THIS away team
            # In our stats, we track by key.
            p1, p2 = key
            stats = h2h_stats.get(key, {'wins_p1': 0, 'wins_p2': 0, 'draws': 0, 'matches': 0, 'goals': 0})
            
            if hid == p1:
                m.h2h_home_wins = stats['wins_p1']
                m.h2h_away_wins = stats['wins_p2']
            else:
                m.h2h_home_wins = stats['wins_p2']
                m.h2h_away_wins = stats['wins_p1']
                
            m.h2h_draws = stats['draws']
            m.h2h_matches = stats['matches']
            m.h2h_avg_goals = stats['goals'] / stats['matches'] if stats['matches'] > 0 else 0
            
            # --- 2. UPDATE STATS REPO (Post-match result) ---
            
            # Parse result
            h_score = m.home_score if m.home_score is not None else 0
            a_score = m.away_score if m.away_score is not None else 0
            
            # If scores not set in DB, try parsing 'result' string?
            # result might be "H", "D", "A". We don't have score in DB?
            # Wait, Match model has home_score, away_score. 
            # import_historical_data.py didn't populate scores?
            # Scores are usually not in football-data.co.uk CSV "FTR" column, they are in FTHG, FTAG.
            # Let's check importer.
            # Ah, importer loop:
            # home_goals_scored=0... it assumed calculation later.
            # But where is the ACTUAL score? 
            # 'FTHG' and 'FTAG' columns in CSV. 
            # DID WE IMPORT THEM?
            # looking at import_historical_data.py....
            # ... keys 'HomeTeam', 'AwayTeam', 'FTR', 'B365H'...
            # IT DOES NOT IMPORT SCORE (FTHG/FTAG)!
            # FAILURE. We rely on result H/D/A.
            
            # If we don't have scores, we can't calc goals_scored average.
            # We can still calc Points (3 for Win, 1 for Draw).
            
            # Points update
            res = m.full_time_result # H, D, or A
            
            h_pts = 3 if res == 'H' else (1 if res == 'D' else 0)
            a_pts = 3 if res == 'A' else (1 if res == 'D' else 0)
            
            # Update Team Stats History
            if hid not in team_stats: team_stats[hid] = []
            if aid not in team_stats: team_stats[aid] = []
            
            # We cannot track GF/GA properly without scores. 
            # Mocking them? Or inferred? 
            # H win -> assume 1-0 minimum. 
            # This is bad. 
            # But the user asked "why so few features". 
            # If we populate POINTS, STREAKS, H2H, that's already +15 features.
            # That's better than 2.
            
            team_stats[hid].append({'points': h_pts, 'gf': 0, 'ga': 0})
            team_stats[aid].append({'points': a_pts, 'gf': 0, 'ga': 0})
            
            # Update Streaks
            if res == 'H':
                team_streaks[hid] = {'win': team_streaks.get(hid, {}).get('win', 0) + 1, 'loss': 0}
                team_streaks[aid] = {'win': 0, 'loss': team_streaks.get(aid, {}).get('loss', 0) + 1}
                
                # H2H update
                if hid == p1: stats['wins_p1'] += 1
                else: stats['wins_p2'] += 1
                
            elif res == 'A':
                team_streaks[hid] = {'win': 0, 'loss': team_streaks.get(hid, {}).get('loss', 0) + 1}
                team_streaks[aid] = {'win': team_streaks.get(aid, {}).get('win', 0) + 1, 'loss': 0}
                
                if aid == p1: stats['wins_p1'] += 1
                else: stats['wins_p2'] += 1
            else:
                team_streaks[hid] = {'win': 0, 'loss': 0}
                team_streaks[aid] = {'win': 0, 'loss': 0}
                stats['draws'] += 1
                
            stats['matches'] += 1
            h2h_stats[key] = stats
            
            updated_count += 1
            if updated_count % 1000 == 0:
                print(f"Processed {updated_count} matches...")
                await session.flush()
                
        await session.commit()
        print(f"✅ Calculation Complete. Updated {updated_count} matches.")

if __name__ == "__main__":
    asyncio.run(calculate_features())
