"""
Automated Prediction Engine for Live Betting - CORRECT VERSION

Uses exact 36 features from the trained XGBoost model.
"""

import os
import numpy as np
import xgboost as xgb
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import logging

from backend.paths import MODELS_DIR

logger = logging.getLogger(__name__)

# EXACT 36 features from trained model (verified from error message)
FEATURE_NAMES = [
    'home_recent_points', 'away_recent_points',
    'home_goals_scored', 'away_goals_scored', 
    'home_goals_conceded', 'away_goals_conceded',
    'home_attack_strength', 'away_attack_strength',
    'home_xg', 'away_xg',
    'home_squad_value', 'away_squad_value',
    'home_squad_avg_age', 'away_squad_avg_age',
    'h2h_home_wins', 'h2h_draws', 'h2h_away_wins', 'h2h_matches', 'h2h_avg_goals',
    'home_home_points', 'away_away_points',
    'home_rest_days', 'away_rest_days',
    'home_win_streak', 'home_loss_streak', 'away_win_streak', 'away_loss_streak',
   'league_id',  # THIS IS THE 28TH FEATURE (NOT ENVIRONMENTAL)
    'home_recent_rating', 'away_recent_rating', 
    'home_recent_gk_rating', 'away_recent_gk_rating',
    'home_recent_top_rating', 'away_recent_top_rating',
    'home_recent_momentum', 'away_recent_momentum'
]

class PredictionEngine:
    """Generates ML predictions and betting recommendations."""
    
    # Risk settings
    MIN_CONFIDENCE = 0.60
    MIN_EDGE = 0.05
    MAX_STAKE_PCT = 0.03
    KELLY_FRACTION = 0.25
    MAX_BETS_PER_DAY = 10
    MIN_STAKE = 5.0
    
    def __init__(self, model_path: str = os.path.join(MODELS_DIR, "model_xgb.json")):
        """Load XGBoost model."""
        self.model = xgb.Booster()
        self.model.load_model(model_path)
        logger.info(f"Loaded model from {model_path}")
    
    def extract_features(self, match: Dict) -> List[float]:
        """Extract features in exact order."""
        row = []
        for fname in FEATURE_NAMES:
            val = match.get(fname)
            
            if val is None:
                if fname == 'league_id':
                    val = 39
                elif fname in ['home_squad_avg_age', 'away_squad_avg_age']:
                    val = 26.5
                elif fname in ['home_attack_strength', 'away_attack_strength']:
                    val = 1.0
                elif fname in ['home_recent_rating', 'away_recent_rating']:
                    val = 6.8
                elif fname in ['home_recent_gk_rating', 'away_recent_gk_rating']:
                    val = 6.5
                elif fname in ['home_recent_top_rating', 'away_recent_top_rating']:
                    val = 7.5
                elif fname in ['home_recent_momentum', 'away_recent_momentum']:
                    val = 400.0
                elif fname in ['home_squad_value', 'away_squad_value']:
                    val = 300.0
                else:
                    val = 0
            
            row.append(float(val))
        return row

    
    def predict_probabilities(self, match: Dict) -> Tuple[float, float, float]:
        """Generate probability predictions."""
        features = self.extract_features(match)
        dmatrix = xgb.DMatrix([features], feature_names=FEATURE_NAMES)
        probs = self.model.predict(dmatrix)[0]
        probs = probs / probs.sum()
        return float(probs[0]), float(probs[1]), float(probs[2])
    
    def calculate_ev(self, prob: float, odds: float) -> float:
        return (prob * odds) - 1.0
    
    def calculate_edge(self, prob: float, odds: float) -> float:
        return prob - (1.0 / odds)
    
    def calculate_kelly_stake(self, prob: float, odds: float, bankroll: float) -> float:
        edge = self.calculate_edge(prob, odds)
        kelly = (edge * odds - 1) / (odds - 1) if odds > 1 else 0
        stake = bankroll * kelly * self.KELLY_FRACTION
        max_stake = bankroll * self.MAX_STAKE_PCT
        return round(min(stake, max_stake), 2)
    
    def evaluate_bet(self, match: Dict, bankroll: float) -> Optional[Dict]:
        """Evaluate match for betting opportunity."""
        p_h, p_d, p_a = self.predict_probabilities(match)
        
        odds = match.get('odds', {})
        o_h, o_d, o_a = odds.get('home'), odds.get('draw'), odds.get('away')
        
        if not all([o_h, o_d, o_a]):
            return None
        
        best_bet = None
        best_ev = -1
        
        for outcome, prob, odd in [('H', p_h, o_h), ('D', p_d, o_d), ('A', p_a, o_a)]:
            ev = self.calculate_ev(prob, odd)
            edge = self.calculate_edge(prob, odd)
            
            if prob < self.MIN_CONFIDENCE or edge < self.MIN_EDGE or ev <= 0:
                continue
            
            stake = self.calculate_kelly_stake(prob, odd, bankroll)
            if stake < self.MIN_STAKE:
                continue
            
            if ev > best_ev:
                best_ev = ev
                best_bet = {
                    'match_id': match.get('id'),
                    'home_team': match.get('home_team'),
                    'away_team': match.get('away_team'),
                    'selected_outcome': outcome,
                    'prediction_home': p_h,
                    'prediction_draw': p_d,
                    'prediction_away': p_a,
                    'confidence': prob,
                    'edge': edge,
                    'expected_value': ev,
                    'odds': odd,
                    'stake': stake,
                    'kelly_fraction': self.KELLY_FRACTION,
                    'bankroll_before': bankroll
                }
        
        return best_bet
    
    def generate_predictions(self, matches: List[Dict], bankroll: float) -> List[Dict]:
        """Generate betting recommendations."""
        bets = []
        for match in matches:
            bet = self.evaluate_bet(match, bankroll)
            if bet:
                bets.append(bet)
                logger.info(f"BET: {bet['home_team']} vs {bet['away_team']} | {bet['selected_outcome']} @ {bet['odds']:.2f} | ${bet['stake']:.2f}")
            if len(bets) >= self.MAX_BETS_PER_DAY:
                break
        
        bets.sort(key=lambda x: x['expected_value'], reverse=True)
        logger.info(f"Generated {len(bets)} bets from {len(matches)} matches")
        return bets
