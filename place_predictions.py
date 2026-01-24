"""
Make predictions for upcoming matches using the trained model.

Since we don't have live fixture data, this demonstrates how predictions would be made.
"""
import xgboost as xgb
import pandas as pd
import numpy as np
from backend.betting.value_scorer import ValueScorer

# Load model
model = xgb.Booster()
model.load_model('model_xgb.json')

# Example: Predict for a hypothetical match
# In production, this would fetch from live API

def predict_match(home_team_data, away_team_data):
    """Make prediction for a match."""
    
    # Combine features (27 total)
    features = pd.DataFrame([{
        # Basic form (10)
        'home_recent_points': home_team_data.get('recent_points', 0),
        'away_recent_points': away_team_data.get('recent_points', 0),
        'home_goals_scored': home_team_data.get('goals_scored', 0),
        'away_goals_scored': away_team_data.get('goals_scored', 0),
        'home_goals_conceded': home_team_data.get('goals_conceded', 0),
        'away_goals_conceded': away_team_data.get('goals_conceded', 0),
        'home_attack_strength': home_team_data.get('attack_strength', 1.0),
        'away_attack_strength': away_team_data.get('attack_strength', 1.0),
        'home_xg': home_team_data.get('xg', 0),
        'away_xg': away_team_data.get('xg', 0),
        
        # Squad values (4)
        'home_squad_value': home_team_data.get('squad_value', 300),
        'away_squad_value': away_team_data.get('squad_value', 300),
        'home_squad_avg_age': home_team_data.get('avg_age', 26.5),
        'away_squad_avg_age': away_team_data.get('avg_age', 26.5),
        
        # Advanced features (13)
        'h2h_home_wins': home_team_data.get('h2h_wins', 0),
        'h2h_draws': home_team_data.get('h2h_draws', 0),
        'h2h_away_wins': away_team_data.get('h2h_wins', 0),
        'h2h_matches': home_team_data.get('h2h_total', 0),
        'h2h_avg_goals': home_team_data.get('h2h_avg_goals', 0),
        'home_home_points': home_team_data.get('home_points', 0),
        'away_away_points': away_team_data.get('away_points', 0),
        'home_rest_days': home_team_data.get('rest_days', 7),
        'away_rest_days': away_team_data.get('rest_days', 7),
        'home_win_streak': home_team_data.get('win_streak', 0),
        'home_loss_streak': home_team_data.get('loss_streak', 0),
        'away_win_streak': away_team_data.get('win_streak', 0),
        'away_loss_streak': away_team_data.get('loss_streak', 0),
    }])
    
    # Predict probabilities
    dmatrix = xgb.DMatrix(features)
    probs = model.predict(dmatrix)[0]
    
    # Value scoring
    scorer = ValueScorer()
    
    # Assuming odds of 2.0, 3.5, 4.5 (home, draw, away)
    odds_home = 2.0
    market_prob_home = 1 / odds_home
    
    value_result = scorer.calculate_value_score(
        model_prob=probs[0],
        market_prob=market_prob_home,
        probabilities=probs,
        recent_points=home_team_data.get('recent_points', 0),
        recent_variance=0.5,
        h2h_record={
            'wins': home_team_data.get('h2h_wins', 0),
            'draws': home_team_data.get('h2h_draws', 0),
            'losses': away_team_data.get('h2h_wins', 0),
            'total': home_team_data.get('h2h_total', 0)
        },
        odds=odds_home
    )
    
    return {
        'probabilities': {
            'home': probs[0],
            'draw': probs[1],
            'away': probs[2]
        },
        'value_score': value_result['overall_score'],
        'recommendation': value_result['recommendation'],
        'components': value_result['components']
    }

# Example prediction: Man City vs Liverpool (hypothetical)
print("="*70)
print("�� SAMPLE PREDICTION - Man City vs Liverpool")
print("="*70)

man_city = {
    'recent_points': 13,  # 4W 1D
    'goals_scored': 12,
    'goals_conceded': 3,
    'attack_strength': 1.8,
    'squad_value': 1100,
    'avg_age': 26.5,
    'h2h_wins': 3,
    'h2h_draws': 1,
    'h2h_total': 5,
    'home_points': 9,
    'rest_days': 4,
    'win_streak': 3
}

liverpool = {
    'recent_points': 12,
    'goals_scored': 10,
    'goals_conceded': 4,
    'attack_strength': 1.6,
    'squad_value': 950,
    'avg_age': 26.2,
    'h2h_wins': 1,
    'h2h_draws': 1,
    'h2h_total': 5,
    'away_points': 7,
    'rest_days': 3,
    'win_streak': 2
}

result = predict_match(man_city, liverpool)

print(f"\nModel Predictions:")
print(f"  Home Win: {result['probabilities']['home']:.1%}")
print(f"  Draw:     {result['probabilities']['draw']:.1%}")
print(f"  Away Win: {result['probabilities']['away']:.1%}")

print(f"\nValue Score: {result['value_score']:.3f}")
print(f"Recommendation: {result['recommendation'].upper()}")

print(f"\nComponent Breakdown:")
for comp, score in result['components'].items():
    print(f"  {comp:12s}: {score:.3f}")

print("\n" + "="*70)
print("💡 To place real bets, you need:")
print("  1. Live fixture data (API-Football or similar)")
print("  2. Current team form/stats")
print("  3. Real-time betting odds")
print("="*70)
