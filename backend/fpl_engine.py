import requests
import heapq

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"

# Mapping FPL Team IDs/Names to our DB names (approximate)
# FPL usually has standard names, but we need to match "Man City" vs "Man City" etc.
# Ideally we fetch this mapping dynamically or hardcode top teams for MVP.
# FPL 24/25 typical IDs (Need to verifying dynamically)

def fetch_fpl_data():
    try:
        r = requests.get(FPL_URL)
        if r.status_code != 200:
            return None
        return r.json()
    except:
        return None

def get_team_status(team_name_db):
    data = fetch_fpl_data()
    if not data:
        return {"form_rating": 5.0, "key_injuries": []} # Neutral default
        
    teams = data['teams']
    elements = data['elements'] # Players
    
    # 1. Find FPL Team ID
    team_id = None
    # Simple fuzzy match or exact match
    # DB: "Man City", FPL: "Man City"
    # DB: "Man United", FPL: "Man Utd"
    name_map = {
        "Man United": "Man Utd",
        "Sheffield United": "Sheffield Utd",
        "Nott'm Forest": "Nott'm Forest",
        "Wolves": "Wolves",
        "Spurs": "Spurs" # DB might be Tottenham
    }
    
    search_name = name_map.get(team_name_db, team_name_db)
    
    for t in teams:
        if t['name'] == search_name or t['short_name'] == search_name or search_name in t['name']:
            team_id = t['id']
            break
            
    if not team_id:
        return {"form_rating": 5.0, "key_injuries": [], "note": "Team not found in FPL"}

    # 2. Get Players for this team
    team_players = [p for p in elements if p['team'] == team_id]
    
    # 3. Calculate "Squad Form" (Top 11 players by form)
    # FPL 'form' is a string "5.0", need to cast
    team_players.sort(key=lambda x: float(x['form']), reverse=True)
    top_11 = team_players[:11]
    avg_form = sum(float(p['form']) for p in top_11) / 11.0
    
    # 4. Identify Key Injuries
    # Definition: Top 3 players by 'influence' or 'value' who have < 75% chance of playing
    # Sort by 'influence' (string)
    team_players.sort(key=lambda x: float(x['influence']), reverse=True)
    
    key_injuries = []
    for p in team_players[:5]: # Check top 5 influential players
        status = p['chance_of_playing_next_round']
        if status is not None and status < 75:
            key_injuries.append(f"{p['web_name']} ({status}%)")
            
    return {
        "form_rating": avg_form,
        "key_injuries": key_injuries,
        "fpl_name": search_name
    }
