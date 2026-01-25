#!/usr/bin/env python3
"""
Comprehensive Stadium Database - All Major European Leagues
Covers: Premier League, La Liga, Bundesliga,Serie A, Ligue 1
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Stadium, Team, sync_engine, Base

# Comprehensive stadium data for major European leagues
ALL_STADIUMS = [
    # PREMIER LEAGUE (England)
    {"team": "Arsenal", "stadium": "Emirates Stadium", "city": "London", "lat": 51.5549, "lon": -0.1084, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Aston Villa", "stadium": "Villa Park", "city": "Birmingham", "lat": 52.5094, "lon": -1.8847, "avg_temp": 10.5, "tz": "Europe/London"},
    {"team": "Bournemouth", "stadium": "Vitality Stadium", "city": "Bournemouth", "lat": 50.7351, "lon": -1.8381, "avg_temp": 11.5, "tz": "Europe/London"},
    {"team": "Brentford", "stadium": "Gtech Community Stadium", "city": "London", "lat": 51.4907, "lon": -0.2889, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Brighton", "stadium": "American Express Stadium", "city": "Brighton", "lat": 50.8609, "lon": -0.0832, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Burnley", "stadium": "Turf Moor", "city": "Burnley", "lat": 53.7889, "lon": -2.2303, "avg_temp": 9.5, "tz": "Europe/London"},
    {"team": "Chelsea", "stadium": "Stamford Bridge", "city": "London", "lat": 51.4816, "lon": -0.1909, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Crystal Palace", "stadium": "Selhurst Park", "city": "London", "lat": 51.3984, "lon": -0.0854, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Everton", "stadium": "Goodison Park", "city": "Liverpool", "lat": 53.4388, "lon": -2.9663, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Fulham", "stadium": "Craven Cottage", "city": "London", "lat": 51.4748, "lon": -0.2217, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Liverpool", "stadium": "Anfield", "city": "Liverpool", "lat": 53.4308, "lon": -2.9609, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Luton", "stadium": "Kenilworth Road", "city": "Luton", "lat": 51.8841, "lon": -0.4317, "avg_temp": 10.5, "tz": "Europe/London"},
    {"team": "Man City", "stadium": "Etihad Stadium", "city": "Manchester", "lat": 53.4831, "lon": -2.2004, "avg_temp": 9.7, "tz": "Europe/London"},
    {"team": "Man United", "stadium": "Old Trafford", "city": "Manchester", "lat": 53.4631, "lon": -2.2913, "avg_temp": 9.7, "tz": "Europe/London"},
    {"team": "Newcastle", "stadium": "St James' Park", "city": "Newcastle", "lat": 54.9756, "lon": -1.6217, "avg_temp": 9.0, "tz": "Europe/London"},
    {"team": "Nott'm Forest", "stadium": "City Ground", "city": "Nottingham", "lat": 52.9397, "lon": -1.1325, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Sheffield United", "stadium": "Bramall Lane", "city": "Sheffield", "lat": 53.3703, "lon": -1.4708, "avg_temp": 9.5, "tz": "Europe/London"},
    {"team": "Tottenham", "stadium": "Tottenham Hotspur Stadium", "city": "London", "lat": 51.6042, "lon": -0.0665, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "West Ham", "stadium": "London Stadium", "city": "London", "lat": 51.5386, "lon": -0.0165, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Wolves", "stadium": "Molineux Stadium", "city": "Wolverhampton", "lat": 52.5902, "lon": -2.1304, "avg_temp": 9.8, "tz": "Europe/London"},
    {"team": "Leicester", "stadium": "King Power Stadium", "city": "Leicester", "lat": 52.6204, "lon": -1.1424, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Southampton", "stadium": "St Mary's Stadium", "city": "Southampton", "lat": 50.9059, "lon": -1.3910, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Watford", "stadium": "Vicarage Road", "city": "Watford", "lat": 51.6499, "lon": -0.4016, "avg_temp": 10.5, "tz": "Europe/London"},
    {"team": "Norwich", "stadium": "Carrow Road", "city": "Norwich", "lat": 52.6222, "lon": 1.3089, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Leeds", "stadium": "Elland Road", "city": "Leeds", "lat": 53.7779, "lon": -1.5720, "avg_temp": 9.5, "tz": "Europe/London"},
    {"team": "West Brom", "stadium": "The Hawthorns", "city": "West Bromwich", "lat": 52.5092, "lon": -1.9643, "avg_temp": 10.0, "tz": "Europe/London"},
    
    # LA LIGA (Spain)
    {"team": "Real Madrid", "stadium": "Santiago Bernabéu", "city": "Madrid", "lat": 40.4531, "lon": -3.6885, "avg_temp": 15.0, "tz": "Europe/Madrid"},
    {"team": "Barcelona", "stadium": "Camp Nou", "city": "Barcelona", "lat": 41.3809, "lon": 2.1228, "avg_temp": 15.5, "tz": "Europe/Madrid"},
    {"team": "Ath Madrid", "stadium": "Metropolitano", "city": "Madrid", "lat": 40.4362, "lon": -3.5995, "avg_temp": 15.0, "tz": "Europe/Madrid"},
    {"team": "Sevilla", "stadium": "Ramón Sánchez-Pizjuán", "city": "Seville", "lat": 37.3839, "lon": -5.9706, "avg_temp": 19.0, "tz": "Europe/Madrid"},
    {"team": "Valencia", "stadium": "Mestalla", "city": "Valencia", "lat": 39.4748, "lon": -0.3583, "avg_temp": 17.5, "tz": "Europe/Madrid"},
    {"team": "Villarreal", "stadium": "Estadio de la Cerámica", "city": "Villarreal", "lat": 39.9442, "lon": -0.1037, "avg_temp": 17.0, "tz": "Europe/Madrid"},
    {"team": "Ath Bilbao", "stadium": "San Mamés", "city": "Bilbao", "lat": 43.2641, "lon": -2.9495, "avg_temp": 14.0, "tz": "Europe/Madrid"},
    {"team": "Real Sociedad", "stadium": "Anoeta", "city": "San Sebastián", "lat": 43.3013, "lon": -1.9745, "avg_temp": 14.0, "tz": "Europe/Madrid"},
    {"team": "Real Betis", "stadium": "Benito Villamarín", "city": "Seville", "lat": 37.3564, "lon": -5.9816, "avg_temp": 19.0, "tz": "Europe/Madrid"},
    {"team": "Alaves", "stadium": "Mendizorroza", "city": "Vitoria", "lat": 42.8386, "lon": -2.6882, "avg_temp": 12.5, "tz": "Europe/Madrid"},
    {"team": "Getafe", "stadium": "Coliseum Alfonso Pérez", "city": "Getafe", "lat": 40.3255, "lon": -3.7149, "avg_temp": 15.0, "tz": "Europe/Madrid"},
    {"team": "Granada", "stadium": "Nuevo Los Cármenes", "city": "Granada", "lat": 37.1523, "lon": -3.6041, "avg_temp": 15.5, "tz": "Europe/Madrid"},
    {"team": "Espanyol", "stadium": "RCDE Stadium", "city": "Barcelona", "lat": 41.3479, "lon": 2.0753, "avg_temp": 15.5, "tz": "Europe/Madrid"},
    {"team": "Levante", "stadium": "Ciutat de València", "city": "Valencia", "lat": 39.4766, "lon": -0.3684, "avg_temp": 17.5, "tz": "Europe/Madrid"},
    {"team": "Osasuna", "stadium": "El Sadar", "city": "Pamplona", "lat": 42.7968, "lon": -1.6373, "avg_temp": 13.0, "tz": "Europe/Madrid"},
    {"team": "Valladolid", "stadium": "José Zorrilla", "city": "Valladolid", "lat": 41.6441, "lon": -4.7618, "avg_temp": 12.0, "tz": "Europe/Madrid"},
    {"team": "Celta", "stadium": "Balaídos", "city": "Vigo", "lat": 42.2118, "lon": -8.7397, "avg_temp": 14.5, "tz": "Europe/Madrid"},
    {"team": "Eibar", "stadium": "Ipurua", "city": "Eibar", "lat": 43.1836, "lon": -2.4713, "avg_temp": 13.5, "tz": "Europe/Madrid"},
    {"team": "Cadiz", "stadium": "Ramón de Carranza", "city": "Cádiz", "lat": 36.5032, "lon": -6.2729, "avg_temp": 18.0, "tz": "Europe/Madrid"},
    {"team": "Elche", "stadium": "Martínez Valero", "city": "Elche", "lat": 38.2668, "lon": -0.6908, "avg_temp": 18.0, "tz": "Europe/Madrid"},
    {"team": "Mallorca", "stadium": "Son Moix", "city": "Palma", "lat": 39.5901, "lon": 2.6341, "avg_temp": 17.0, "tz": "Europe/Madrid"},
    {"team": "Girona", "stadium": "Montilivi", "city": "Girona", "lat": 41.9598, "lon": 2.8269, "avg_temp": 14.5, "tz": "Europe/Madrid"},
    
    # BUNDESLIGA (Germany)
    {"team": "Bayern Munich", "stadium": "Allianz Arena", "city": "Munich", "lat": 48.2188, "lon": 11.6248, "avg_temp": 8.5, "tz": "Europe/Berlin"},
    {"team": "Dortmund", "stadium": "Signal Iduna Park", "city": "Dortmund", "lat": 51.4926, "lon": 7.4516, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "RB Leipzig", "stadium": "Red Bull Arena", "city": "Leipzig", "lat": 51.3459, "lon": 12.3481, "avg_temp": 8.5, "tz": "Europe/Berlin"},
    {"team": "Leverkusen", "stadium": "BayArena", "city": "Leverkusen", "lat": 51.0382, "lon": 7.0023, "avg_temp": 10.0, "tz": "Europe/Berlin"},
    {"team": "Frankfurt", "stadium": "Deutsche Bank Park", "city": "Frankfurt", "lat": 50.0685, "lon": 8.6452, "avg_temp": 10.0, "tz": "Europe/Berlin"},
    {"team": "Wolfsburg", "stadium": "Volkswagen Arena", "city": "Wolfsburg", "lat": 52.4317, "lon": 10.8037, "avg_temp": 8.5, "tz": "Europe/Berlin"},
    {"team": "Monchengladbach", "stadium": "Borussia-Park", "city": "Mönchengladbach", "lat": 51.1745, "lon": 6.3855, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Hoffenheim", "stadium": "PreZero Arena", "city": "Sinsheim", "lat": 49.2392, "lon": 8.8866, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Freiburg", "stadium": "Europa-Park Stadion", "city": "Freiburg", "lat": 47.9889, "lon": 7.8933, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Hertha", "stadium": "Olympiastadion", "city": "Berlin", "lat": 52.5147, "lon": 13.2395, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    {"team": "Union Berlin", "stadium": "An der Alten Försterei", "city": "Berlin", "lat": 52.4572, "lon": 13.5687, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    {"team": "Stuttgart", "stadium": "Mercedes-Benz Arena", "city": "Stuttgart", "lat": 48.7924, "lon": 9.2324, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    {"team": "Mainz", "stadium": "MEWA Arena", "city": "Mainz", "lat": 49.9842, "lon": 8.2244, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Augsburg", "stadium": "WWK Arena", "city": "Augsburg", "lat": 48.3237, "lon": 10.8848, "avg_temp": 8.5, "tz": "Europe/Berlin"},
    {"team": "FC Koln", "stadium": "RheinEnergieStadion", "city": "Cologne", "lat": 50.9336, "lon": 6.8753, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Schalke 04", "stadium": "Veltins-Arena", "city": "Gelsenkirchen", "lat": 51.5545, "lon": 7.0673, "avg_temp": 9.5, "tz": "Europe/Berlin"},
    {"team": "Werder Bremen", "stadium": "Weserstadion", "city": "Bremen", "lat": 53.0664, "lon": 8.8375, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    {"team": "Hannover", "stadium": "HDI-Arena", "city": "Hanover", "lat": 52.3600, "lon": 9.7313, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    {"team": "Hamburg", "stadium": "Volksparkstadion", "city": "Hamburg", "lat": 53.5872, "lon": 9.8987, "avg_temp": 9.0, "tz": "Europe/Berlin"},
    
    # SERIE A (Italy)
    {"team": "Juventus", "stadium": "Allianz Stadium", "city": "Turin", "lat": 45.1096, "lon": 7.6411, "avg_temp": 12.0, "tz": "Europe/Rome"},
    {"team": "AC Milan", "stadium": "San Siro", "city": "Milan", "lat": 45.4781, "lon": 9.1241, "avg_temp": 13.0, "tz": "Europe/Rome"},
    {"team": "Inter", "stadium": "San Siro", "city": "Milan", "lat": 45.4781, "lon": 9.1241, "avg_temp": 13.0, "tz": "Europe/Rome"},
    {"team": "Napoli", "stadium": "Stadio Diego Armando Maradona", "city": "Naples", "lat": 40.8279, "lon": 14.1931, "avg_temp": 16.0, "tz": "Europe/Rome"},
    {"team": "Roma", "stadium": "Stadio Olimpico", "city": "Rome", "lat": 41.9341, "lon": 12.4547, "avg_temp": 15.5, "tz": "Europe/Rome"},
    {"team": "Lazio", "stadium": "Stadio Olimpico", "city": "Rome", "lat": 41.9341, "lon": 12.4547, "avg_temp": 15.5, "tz": "Europe/Rome"},
    {"team": "Atalanta", "stadium": "Gewiss Stadium", "city": "Bergamo", "lat": 45.7095, "lon": 9.6809, "avg_temp": 12.5, "tz": "Europe/Rome"},
    {"team": "Fiorentina", "stadium": "Artemio Franchi", "city": "Florence", "lat": 43.7807, "lon": 11.2825, "avg_temp": 14.0, "tz": "Europe/Rome"},
    {"team": "Torino", "stadium": "Stadio Olimpico Grande Torino", "city": "Turin", "lat": 45.0415, "lon": 7.6407, "avg_temp": 12.0, "tz": "Europe/Rome"},
    {"team": "Sassuolo", "stadium": "Mapei Stadium", "city": "Reggio Emilia", "lat": 44.6957, "lon": 10.6327, "avg_temp": 13.0, "tz": "Europe/Rome"},
    {"team": "Sampdoria", "stadium": "Luigi Ferraris", "city": "Genoa", "lat": 44.4166, "lon": 8.9532, "avg_temp": 14.0, "tz": "Europe/Rome"},
    {"team": "Genoa", "stadium": "Luigi Ferraris", "city": "Genoa", "lat": 44.4166, "lon": 8.9532, "avg_temp": 14.0, "tz": "Europe/Rome"},
    {"team": "Verona", "stadium": "Stadio Marc'Antonio Bentegodi", "city": "Verona", "lat": 45.4352, "lon": 10.9686, "avg_temp": 13.0, "tz": "Europe/Rome"},
    {"team": "Udinese", "stadium": "Dacia Arena", "city": "Udine", "lat": 46.0825, "lon": 13.2174, "avg_temp": 12.0, "tz": "Europe/Rome"},
    {"team": "Bologna", "stadium": "Renato Dall'Ara", "city": "Bologna", "lat": 44.4923, "lon": 11.3095, "avg_temp": 13.5, "tz": "Europe/Rome"},
    {"team": "Cagliari", "stadium": "Sardegna Arena", "city": "Cagliari", "lat": 39.2007, "lon": 9.1372, "avg_temp": 16.5, "tz": "Europe/Rome"},
    {"team": "Spezia", "stadium": "Alberto Picco", "city": "La Spezia", "lat": 44.1078, "lon": 9.8291, "avg_temp": 14.5, "tz": "Europe/Rome"},
    {"team": "Venezia", "stadium": "Pier Luigi Penzo", "city": "Venice", "lat": 45.4549, "lon": 12.3827, "avg_temp": 13.5, "tz": "Europe/Rome"},
    {"team": "Empoli", "stadium": "Carlo Castellani", "city": "Empoli", "lat": 43.7262, "lon": 10.9543, "avg_temp": 14.0, "tz": "Europe/Rome"},
    {"team": "Salernitana", "stadium": "Arechi", "city": "Salerno", "lat": 40.7366, "lon": 14.7989, "avg_temp": 16.0, "tz": "Europe/Rome"},
    {"team": "Lecce", "stadium": "Via del Mare", "city": "Lecce", "lat": 40.3595, "lon": 18.1426, "avg_temp": 16.5, "tz": "Europe/Rome"},
    {"team": "Parma", "stadium": "Ennio Tardini", "city": "Parma", "lat": 44.7937, "lon": 10.3386, "avg_temp": 13.0, "tz": "Europe/Rome"},
    {"team": "Chievo", "stadium": "Marc'Antonio Bentegodi", "city": "Verona", "lat": 45.4352, "lon": 10.9686, "avg_temp": 13.0, "tz": "Europe/Rome"},
    
    # LIGUE 1 (France)
    {"team": "Paris SG", "stadium": "Parc des Princes", "city": "Paris", "lat": 48.8414, "lon": 2.2531, "avg_temp": 11.0, "tz": "Europe/Paris"},
    {"team": "Marseille", "stadium": "Stade Vélodrome", "city": "Marseille", "lat": 43.2699, "lon": 5.3958, "avg_temp": 15.5, "tz": "Europe/Paris"},
    {"team": "Lyon", "stadium": "Groupama Stadium", "city": "Lyon", "lat": 45.7655, "lon": 4.9821, "avg_temp": 11.5, "tz": "Europe/Paris"},
    {"team": "Monaco", "stadium": "Stade Louis II", "city": "Monaco", "lat": 43.7276, "lon": 7.4154, "avg_temp": 15.5, "tz": "Europe/Paris"},
    {"team": "Lille", "stadium": "Stade Pierre-Mauroy", "city": "Lille", "lat": 50.6119, "lon": 3.1304, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Nice", "stadium": "Allianz Riviera", "city": "Nice", "lat": 43.7053, "lon": 7.1925, "avg_temp": 15.0, "tz": "Europe/Paris"},
    {"team": "Rennes", "stadium": "Roazhon Park", "city": "Rennes", "lat": 48.1075, "lon": -1.7129, "avg_temp": 11.5, "tz": "Europe/Paris"},
    {"team": "Strasbourg", "stadium": "Stade de la Meinau", "city": "Strasbourg", "lat": 48.5600, "lon": 7.7550, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Montpellier", "stadium": "Stade de la Mosson", "city": "Montpellier", "lat": 43.6225, "lon": 3.8123, "avg_temp": 14.5, "tz": "Europe/Paris"},
    {"team": "Nantes", "stadium": "Stade de la Beaujoire", "city": "Nantes", "lat": 47.2561, "lon": -1.5247, "avg_temp": 12.0, "tz": "Europe/Paris"},
    {"team": "Bordeaux", "stadium": "Matmut Atlantique", "city": "Bordeaux", "lat": 44.8978, "lon": -0.5614, "avg_temp": 13.0, "tz": "Europe/Paris"},
    {"team": "Saint-Etienne", "stadium": "Stade Geoffroy-Guichard", "city": "Saint-Étienne", "lat": 45.4607, "lon": 4.3901, "avg_temp": 11.0, "tz": "Europe/Paris"},
    {"team": "St Etienne", "stadium": "Stade Geoffroy-Guichard", "city": "Saint-Étienne", "lat": 45.4607, "lon": 4.3901, "avg_temp": 11.0, "tz": "Europe/Paris"},
    {"team": "Lens", "stadium": "Stade Bollaert-Delelis", "city": "Lens", "lat": 50.4330, "lon": 2.8152, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Angers", "stadium": "Stade Raymond Kopa", "city": "Angers", "lat": 47.4607, "lon": -0.5310, "avg_temp": 12.0, "tz": "Europe/Paris"},
    {"team": "Brest", "stadium": "Stade Francis-Le Blé", "city": "Brest", "lat": 48.4023, "lon": -4.4611, "avg_temp": 11.5, "tz": "Europe/Paris"},
    {"team": "Reims", "stadium": "Stade Auguste-Delaune", "city": "Reims", "lat": 49.2470, "lon": 4.0275, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Metz", "stadium": "Stade Saint-Symphorien", "city": "Metz", "lat": 49.1098, "lon": 6.1599, "avg_temp": 10.0, "tz": "Europe/Paris"},
    {"team": "Nimes", "stadium": "Stade des Costières", "city": "Nîmes", "lat": 43.8103, "lon": 4.3636, "avg_temp": 14.5, "tz": "Europe/Paris"},
    {"team": "Dijon", "stadium": "Stade Gaston Gérard", "city": "Dijon", "lat": 47.3338, "lon": 5.0687, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Amiens", "stadium": "Stade de la Licorne", "city": "Amiens", "lat": 49.8945, "lon": 2.2630, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Caen", "stadium": "Stade Michel d'Ornano", "city": "Caen", "lat": 49.1797, "lon": -0.3956, "avg_temp": 11.0, "tz": "Europe/Paris"},
    {"team": "Lorient", "stadium": "Stade du Moustoir", "city": "Lorient", "lat": 47.7482, "lon": -3.3684, "avg_temp": 12.0, "tz": "Europe/Paris"},
    {"team": "Toulouse", "stadium": "Stadium de Toulouse", "city": "Toulouse", "lat": 43.5831, "lon": 1.4341, "avg_temp": 13.0, "tz": "Europe/Paris"},
    {"team": "Troyes", "stadium": "Stade de l'Aube", "city": "Troyes", "lat": 48.2622, "lon": 4.0710, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Guingamp", "stadium": "Stade de Roudourou", "city": "Guingamp", "lat": 48.5664, "lon": -3.1591, "avg_temp": 11.0, "tz": "Europe/Paris"},
    {"team": "Clermont Foot", "stadium": "Stade Gabriel Montpied", "city": "Clermont-Ferrand", "lat": 45.7993, "lon": 3.1071, "avg_temp": 10.5, "tz": "Europe/Paris"},
    {"team": "Ajaccio", "stadium": "Stade François Coty", "city": "Ajaccio", "lat": 41.9277, "lon": 8.7658, "avg_temp": 15.5, "tz": "Europe/Paris"},
    {"team": "Ajaccio GFCO", "stadium": "Stade François Coty", "city": "Ajaccio", "lat": 41.9277, "lon": 8.7658, "avg_temp": 15.5, "tz": "Europe/Paris"},
    {"team": "Bastia", "stadium": "Stade Armand Césari", "city": "Bastia", "lat": 42.6644, "lon": 9.4416, "avg_temp": 15.0, "tz": "Europe/Paris"},
]

def seed_all_stadiums():
    """Seed comprehensive stadium data for all major European leagues."""
    Base.metadata.create_all(bind=sync_engine)
    
    session = SyncSessionLocal()
    
    try:
        print("🏟️  Seeding comprehensive European stadium database...")
        print(f"   Covering {len(ALL_STADIUMS)} stadiums across 5 leagues\n")
        
        added = 0
        updated = 0
        skipped = 0
        
        for stadium_data in ALL_STADIUMS:
            # Find team
            team = session.query(Team).filter(Team.name == stadium_data["team"]).first()
            
            if not team:
                skipped += 1
                continue
            
            # Check if stadium exists
            existing = session.query(Stadium).filter(Stadium.team_id == team.id).first()
            
            if existing:
                # Update
                existing.name = stadium_data["stadium"]
                existing.city = stadium_data["city"]
                existing.latitude = stadium_data["lat"]
                existing.longitude = stadium_data["lon"]
                existing.avg_temperature = stadium_data["avg_temp"]
                existing.timezone = stadium_data["tz"]
                updated += 1
            else:
                # Create
                stadium = Stadium(
                    team_id=team.id,
                    name=stadium_data["stadium"],
                    city=stadium_data["city"],
                    latitude=stadium_data["lat"],
                    longitude=stadium_data["lon"],
                    avg_temperature=stadium_data["avg_temp"],
                    timezone=stadium_data["tz"]
                )
                session.add(stadium)
                added += 1
            
            if (added + updated) % 20 == 0:
                print(f"  ✓ Processed {added + updated} stadiums...")
        
        session.commit()
        print(f"\n✅ Stadium seeding complete:")
        print(f"   Added: {added}")
        print(f"   Updated: {updated}")
        print(f"   Skipped: {skipped} (team not found in DB)")
        print(f"   Total in DB: {added + updated}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error seeding stadiums: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    seed_all_stadiums()
