import pandas as pd
import requests
import io
from datetime import datetime
from sqlalchemy.orm import Session
from .database import SyncSessionLocal as SessionLocal, Team, Match, Odds, init_db, Wallet

# Seasons to fetch: 2014/2015 to 2024/2025 (10 Years)
SEASONS = ["1415", "1516", "1617", "1718", "1819", "1920", "2021", "2122", "2223", "2324", "2425"]
BASE_URL = "https://www.football-data.co.uk/mmz4281/{}/E0.csv"

def fetch_and_process_data():
    session = SessionLocal()
    
    # Ensure wallet exists
    wallet = session.query(Wallet).first()
    if not wallet:
        wallet = Wallet(balance=1000.0)
        session.add(wallet)
        session.commit()
    
    for season in SEASONS:
        url = BASE_URL.format(season)
        print(f"Fetching data for season {season} from {url}...")
        
        try:
            response = requests.get(url)
            if response.status_code != 200:
                print(f"Failed to download data for {season}")
                continue

            # Decode content
            csv_content = response.content.decode('utf-8', errors='ignore') 
            df = pd.read_csv(io.StringIO(csv_content))
            
            process_dataframe(session, df)
            
        except Exception as e:
            print(f"Error processing season {season}: {e}")
            
    print("Calculating engineered features (Recent Form)...")
    calculate_features(session)
    
    session.close()
    print("Data ingestion complete.")

def calculate_features(session):
    # Calculate Form: Points in last 5 games for every match
    # We need to process matches chronologically
    matches = session.query(Match).order_by(Match.date).all()
    
    # Track team history: team_id -> list of dicts {points, goals_for, goals_against}
    team_history = {} 
    
    for m in matches:
        if not m.full_time_result: continue
        
        h_id = m.home_team_id
        a_id = m.away_team_id
        
        # 1. Store Pre-Match Form
        h_stats = team_history.get(h_id, [])
        a_stats = team_history.get(a_id, [])
        
        # Calculate Rolling avgs (Last 5)
        def get_rolling(stats):
            if not stats: return 0, 0, 0
            last_5 = stats[-5:]
            pts = sum(s['pts'] for s in last_5)
            gf = sum(s['gf'] for s in last_5)
            ga = sum(s['ga'] for s in last_5)
            return pts, gf, ga
            
        h_pts, h_gf, h_ga = get_rolling(h_stats)
        a_pts, a_gf, a_ga = get_rolling(a_stats)
        
        m.home_recent_points = h_pts
        m.away_recent_points = a_pts
        m.home_goals_scored = h_gf / 5.0 if h_stats else 0
        m.home_goals_conceded = h_ga / 5.0 if h_stats else 0
        m.away_goals_scored = a_gf / 5.0 if a_stats else 0
        m.away_goals_conceded = a_ga / 5.0 if a_stats else 0
        
        # New Features: Attack Strength (based on Shots + Goals + Corners)
        def get_att_strength(stats):
            if not stats: return 0
            last_5 = stats[-5:]
            # Simple metric: (Goals * 3 + ShotsOnTarget + Corners/2) / Games
            total_val = sum((s['gf']*3 + s['st'] + s['co']/2) for s in last_5)
            return total_val / len(last_5)

        m.home_attack_strength = get_att_strength(h_stats)
        m.away_attack_strength = get_att_strength(a_stats)
        
        # 2. Update History
        h_score = m.home_score if m.home_score is not None else 0
        a_score = m.away_score if m.away_score is not None else 0
        
        if m.full_time_result == 'H':
            h_pts_new, a_pts_new = 3, 0
        elif m.full_time_result == 'D':
            h_pts_new, a_pts_new = 1, 1
        else: 
            h_pts_new, a_pts_new = 0, 3
            
        if h_id not in team_history: team_history[h_id] = []
        if a_id not in team_history: team_history[a_id] = []
        
        # Capture raw stats
        h_st = m.home_shots_target or 0
        a_st = m.away_shots_target or 0
        h_co = m.home_corners or 0
        a_co = m.away_corners or 0
        
        team_history[h_id].append({'pts': h_pts_new, 'gf': h_score, 'ga': a_score, 'st': h_st, 'co': h_co})
        team_history[a_id].append({'pts': a_pts_new, 'gf': a_score, 'ga': h_score, 'st': a_st, 'co': a_co})
        
    session.commit()

def process_dataframe(session, df):
    try:
        for index, row in df.iterrows():
            if pd.isna(row['Date']):
                continue
                
            # Parse Date - usually DD/MM/YYYY
            try:
                match_date = datetime.strptime(row['Date'], "%d/%m/%Y")
            except ValueError:
                try:
                    # Sometimes format changes?
                    match_date = datetime.strptime(row['Date'], "%d/%m/%y")
                except:
                    continue

            home_name = row['HomeTeam']
            away_name = row['AwayTeam']
            
            # Get or create teams
            home_team = get_or_create_team(session, home_name)
            away_team = get_or_create_team(session, away_name)
            
            # Check if match exists
            existing_match = session.query(Match).filter(
                Match.home_team_id == home_team.id,
                Match.away_team_id == away_team.id,
                Match.date == match_date
            ).first()
            
            if existing_match:
                # Update result if it was pending? 
                # For historical data import, we just overwrite or skip
                continue
                
            # Create Match
            match = Match(
                date=match_date,
                home_team_id=home_team.id,
                away_team_id=away_team.id,
                home_score=row['FTHG'] if not pd.isna(row['FTHG']) else None,
                away_score=row['FTAG'] if not pd.isna(row['FTAG']) else None,
                full_time_result=row['FTR'] if not pd.isna(row['FTR']) else None,
                home_shots_target=row['HST'] if not pd.isna(row['HST']) else 0,
                away_shots_target=row['AST'] if not pd.isna(row['AST']) else 0,
                home_corners=row['HC'] if not pd.isna(row['HC']) else 0,
                away_corners=row['AC'] if not pd.isna(row['AC']) else 0
            )
            session.add(match)
            session.flush() # get ID
            
            # Add Odds (using Bet365 as reference)
            if 'B365H' in row and not pd.isna(row['B365H']):
                odds = Odds(
                    match_id=match.id,
                    home_win=row['B365H'],
                    draw=row['B365D'],
                    away_win=row['B365A'],
                    bookmaker="Bet365"
                )
                session.add(odds)
        
        session.commit()
        
    except Exception as e:
        session.rollback()
        print(f"Error during dataframe processing: {e}")

def get_or_create_team(session: Session, name: str):
    team = session.query(Team).filter(Team.name == name).first()
    if not team:
        team = Team(name=name)
        session.add(team)
        session.flush()
    return team

if __name__ == "__main__":
    init_db()
    fetch_and_process_data()
