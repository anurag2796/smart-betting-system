
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
from sklearn.metrics import log_loss, make_scorer
from backend.ml_model import load_training_data
import json
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def tune_hyperparameters(n_iter=200):
    logger.info("loading data...")
    # It returns X (df), y (series), dates (series)
    X_all, y_all, dates = load_training_data()
    
    # Reconstruct DF to filter by league (since league_id is in X)
    df = X_all.copy()
    df['full_time_result'] = y_all # y is mapped 0,1,2 already? Let's check.
    # Actually wait, let's see what y is returned as.
    
    # Based on view_file:
    # df = pd.DataFrame(data)
    # X = df.drop(columns=['target', 'date', 'home_team_id', 'away_team_id', 'home_odds', ...])
    # y = df['target']
    
    # The returned X might NOT have league_id if it was dropped.
    # I need to check if 'league_id' is in the returned X.
    # If not, I can't filter easily unless I modify load_training_data or load it manually.
    
    # If X has league_id, I can do:
    if 'league_id' in X_all.columns:
         df = X_all.copy()
         df['target'] = y_all
         df_pl = df[df['league_id'] == 39].copy()
    else:
         logger.warning("league_id not found in X, using all data")
         df_pl = X_all.copy()
         df_pl['target'] = y_all

    logger.info(f"Loaded {len(df_pl)} matches for tuning.")
    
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
    # Map FTR to 0,1,2
    y = df_pl['target'] # Already mapped in load_training_data?
    
    # Define Parameter Grid
    param_dist = {
        'max_depth': [3, 4, 5, 6, 7, 8, 10],
        'learning_rate': [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3],
        'n_estimators': [100, 200, 300, 500, 700, 1000, 1500],
        'min_child_weight': [1, 3, 5, 7],
        'gamma': [0, 0.1, 0.2, 0.3, 0.4],
        'subsample': [0.6, 0.7, 0.8, 0.9, 1.0],
        'colsample_bytree': [0.6, 0.7, 0.8, 0.9, 1.0],
        'reg_alpha': [0, 0.01, 0.1, 1, 10],
        'reg_lambda': [0.01, 0.1, 1, 10, 100],
        'scale_pos_weight': [1] # Multiclass doesn't use this directly usually, but harmless
    }
    
    # Config XGBoost
    xgb_model = xgb.XGBClassifier(
        objective='multi:softprob',
        num_class=3,
        n_jobs=-1,
        random_state=42,
        eval_metric='mlogloss'
    )
    
    # Time Series Split (Keep logic consistent)
    tscv = TimeSeriesSplit(n_splits=5)
    
    logger.info(f"Starting Randomized Search ({n_iter} iterations)...")
    
    search = RandomizedSearchCV(
        estimator=xgb_model,
        param_distributions=param_dist,
        n_iter=n_iter,
        scoring='neg_log_loss',
        cv=tscv,
        verbose=1,
        random_state=42,
        n_jobs=-1 # Parallelize
    )
    
    search.fit(X, y)
    
    logger.info("Search complete.")
    logger.info(f"Best Log Loss: {-search.best_score_:.4f}")
    logger.info(f"Best Params: {search.best_params_}")
    
    # Save best params
    with open('best_hyperparameters_v2.json', 'w') as f:
        json.dump(search.best_params_, f, indent=4)
        
    return search.best_params_

if __name__ == "__main__":
    tune_hyperparameters(n_iter=200)
