
import json
import xgboost as xgb
import pandas as pd
from backend.ml_model import load_training_data
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def retrain():
    # Load best params
    with open('best_hyperparameters_v2.json', 'r') as f:
        params = json.load(f)
        
    logger.info(f"Loaded params: {params}")
    
    # Load Data
    X_all, y_all, dates = load_training_data()
    
    # Filter PL
    if 'league_id' in X_all.columns:
        df = X_all.copy()
        df['target'] = y_all
        df_pl = df[df['league_id'] == 39].copy()
    else:
        df_pl = X_all.copy()
        df_pl['target'] = y_all
        
    PREDICTORS = [
        'home_recent_points', 'away_recent_points',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_attack_strength', 'away_attack_strength',
        'home_xg', 'away_xg',
        # Squad values (4)
        'home_squad_value', 'away_squad_value',
        'home_squad_avg_age', 'away_squad_avg_age',
        # Advanced features (13)
        'h2h_home_wins', 'h2h_draws', 'h2h_away_wins', 'h2h_matches', 'h2h_avg_goals',
        'home_home_points', 'away_away_points',
        'home_rest_days', 'away_rest_days',
        'home_win_streak', 'home_loss_streak', 'away_win_streak', 'away_loss_streak'
    ]
    
    X = df_pl[PREDICTORS]
    y = df_pl['target']
    
    # Train
    logger.info(f"Training on {len(X)} records...")
    
    # Clean params for XGBClassifier
    if 'scale_pos_weight' in params:
        del params['scale_pos_weight'] # Not for multi-class
        
    model = xgb.XGBClassifier(
        objective='multi:softprob',
        num_class=3,
        n_jobs=-1,
        random_state=42,
        eval_metric='mlogloss',
        **params
    )
    
    model.fit(X, y)
    
    # Save
    model_path = "model_pl_specialist_v2.json"
    model.get_booster().save_model(model_path)
    logger.info(f"Saved model to {model_path}")

if __name__ == "__main__":
    retrain()
