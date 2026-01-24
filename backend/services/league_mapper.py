"""
Team Name Mapping Service

Maps team names across different data sources (API-Football, football-data.co.uk, etc.)
to ensure consistent team identification across leagues.
"""

from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

# Team name mappings: standardized_name -> [variations]
TEAM_MAPPINGS = {
    # Premier League
    "Arsenal": ["Arsenal", "Arsenal FC"],
    "Aston Villa": ["Aston Villa", "Aston Villa FC"],
    "Bournemouth": ["Bournemouth", "AFC Bournemouth", "Bmouth"],
    "Brentford": ["Brentford", "Brentford FC"],
    "Brighton": ["Brighton", "Brighton & Hove Albion", "Brighton and Hove Albion"],
    "Burnley": ["Burnley", "Burnley FC"],
    "Chelsea": ["Chelsea", "Chelsea FC"],
    "Crystal Palace": ["Crystal Palace", "Crystal Palace FC"],
    "Everton": ["Everton", "Everton FC"],
    "Fulham": ["Fulham", "Fulham FC"],
    "Leeds": ["Leeds", "Leeds United", "Leeds United FC"],
    "Leicester": ["Leicester", "Leicester City", "Leicester City FC"],
    "Liverpool": ["Liverpool", "Liverpool FC"],
    "Luton": ["Luton", "Luton Town", "Luton Town FC"],
    "Man City": ["Man City", "Manchester City", "Manchester City FC"],
    "Man United": ["Man United", "Manchester United", "Manchester United FC", "Man Utd"],
    "Newcastle": ["Newcastle", "Newcastle United", "Newcastle United FC"],
    "Norwich": ["Norwich", "Norwich City", "Norwich City FC"],
    "Nottingham Forest": ["Nottingham Forest", "Nott'm Forest", "Nottm Forest"],
    "Sheffield United": ["Sheffield United", "Sheffield Utd", "Sheffield United FC"],
    "Southampton": ["Southampton", "Southampton FC"],
    "Tottenham": ["Tottenham", "Tottenham Hotspur", "Spurs"],
    "Watford": ["Watford", "Watford FC"],
    "West Ham": ["West Ham", "West Ham United", "West Ham United FC"],
    "Wolves": ["Wolves", "Wolverhampton Wanderers", "Wolverhampton"],
    
    # La Liga (Spanish teams)
    "Real Madrid": ["Real Madrid", "Real Madrid CF"],
    "Barcelona": ["Barcelona", "FC Barcelona", "Barça"],
    "Atletico Madrid": ["Atletico Madrid", "Atlético Madrid", "Club Atlético de Madrid"],
    "Sevilla": ["Sevilla", "Sevilla FC"],
    "Valencia": ["Valencia", "Valencia CF"],
    "Real Sociedad": ["Real Sociedad", "Real Sociedad de Fútbol"],
    "Villarreal": ["Villarreal", "Villarreal CF"],
    "Real Betis": ["Real Betis", "Real Betis Balompié"],
    "Athletic Bilbao": ["Athletic Bilbao", "Athletic Club"],
    "Celta Vigo": ["Celta Vigo", "RC Celta de Vigo"],
    
    # Bundesliga (German teams)
    "Bayern Munich": ["Bayern Munich", "FC Bayern München", "Bayern München"],
    "Borussia Dortmund": ["Borussia Dortmund", "BVB", "Dortmund"],
    "RB Leipzig": ["RB Leipzig", "Leipzig"],
    "Bayer Leverkusen": ["Bayer Leverkusen", "Leverkusen", "Bayer 04"],
    "Union Berlin": ["Union Berlin", "FC Union Berlin"],
    "Freiburg": ["Freiburg", "SC Freiburg", "Sport-Club Freiburg"],
    "Eintracht Frankfurt": ["Eintracht Frankfurt", "Frankfurt"],
    "Wolfsburg": ["Wolfsburg", "VfL Wolfsburg"],
    "Borussia Monchengladbach": ["Borussia Monchengladbach", "Mönchengladbach", "Gladbach"],
    "Hoffenheim": ["Hoffenheim", "TSG Hoffenheim"],
    
    # Serie A (Italian teams)
    "Juventus": ["Juventus", "Juventus FC"],
    "Inter Milan": ["Inter Milan", "Inter", "FC Internazionale Milano"],
    "AC Milan": ["AC Milan", "Milan", "AC Milan"],
    "Napoli": ["Napoli", "SSC Napoli"],
    "Roma": ["Roma", "AS Roma"],
    "Lazio": ["Lazio", "SS Lazio"],
    "Atalanta": ["Atalanta", "Atalanta BC"],
    "Fiorentina": ["Fiorentina", "ACF Fiorentina"],
    "Torino": ["Torino", "Torino FC"],
    "Sassuolo": ["Sassuolo", "US Sassuolo"],
    
    # Ligue 1 (French teams)
    "Paris Saint-Germain": ["Paris Saint-Germain", "PSG", "Paris SG"],
    "Marseille": ["Marseille", "Olympique de Marseille", "OM"],
    "Lyon": ["Lyon", "Olympique Lyonnais", "OL"],
    "Monaco": ["Monaco", "AS Monaco"],
    "Lille": ["Lille", "LOSC Lille"],
    "Nice": ["Nice", "OGC Nice"],
    "Rennes": ["Rennes", "Stade Rennais"],
    "Lens": ["Lens", "RC Lens"],
    "Strasbourg": ["Strasbourg", "RC Strasbourg Alsace"],
    "Montpellier": ["Montpellier", "Montpellier HSC"],
}

# Reverse mapping for quick lookup
_REVERSE_MAPPING: Dict[str, str] = {}
for standard_name, variations in TEAM_MAPPINGS.items():
    for variation in variations:
        _REVERSE_MAPPING[variation.lower()] = standard_name


def normalize_team_name(name: str) -> str:
    """
    Normalize a team name to its standard form.
    
    Args:
        name: Raw team name from any data source
        
    Returns:
        Standardized team name, or original if no mapping found
    """
    if not name:
        return name
        
    # Try exact match (case-insensitive)
    normalized = _REVERSE_MAPPING.get(name.lower())
    if normalized:
        return normalized
    
    # If no exact match, return original and log warning
    logger.warning(f"No mapping found for team: {name}")
    return name


def get_team_variations(standard_name: str) -> list:
    """
    Get all known variations of a standardized team name.
    
    Args:
        standard_name: The standardized team name
        
    Returns:
        List of all variations, or empty list if not found
    """
    return TEAM_MAPPINGS.get(standard_name, [])


def add_team_mapping(standard_name: str, variation: str):
    """
    Add a new team name variation to the mapping.
    
    Args:
        standard_name: The standardized team name
        variation: A new variation to add
    """
    if standard_name not in TEAM_MAPPINGS:
        TEAM_MAPPINGS[standard_name] = [standard_name]
    
    if variation not in TEAM_MAPPINGS[standard_name]:
        TEAM_MAPPINGS[standard_name].append(variation)
        _REVERSE_MAPPING[variation.lower()] = standard_name
        logger.info(f"Added mapping: {variation} -> {standard_name}")
