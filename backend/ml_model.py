import xgboost as xgb
import pandas as pd
import numpy as np
from sklearn.metrics import log_loss, brier_score_loss
from sklearn.model_selection import TimeSeriesSplit
from .database import SyncSessionLocal, Match, Odds
import pickle
import os

from .paths import MODELS_DIR

MODEL_PATH = os.path.join(MODELS_DIR, "model_xgb.json")

def load_training_data(include_odds=False):
    """
    Load training data from database using ORM (proper odds loading).
    
    Args:
        include_odds: If True, return odds data for profit-weighted training
    
    Returns:
        If include_odds=False: (X, y, dates)
        If include_odds=True: (X, y, odds_df, dates)
    """
    from .database import SyncSessionLocal, Match, Odds
    from sqlalchemy.orm import joinedload
    
    session = SyncSessionLocal()
    
    try:
        # Query matches with proper odds loading using ORM
        query = session.query(Match).options(
            joinedload(Match.odds)
        ).filter(
            Match.full_time_result.isnot(None)
        )
        
        if include_odds:
            # Only include matches that have odds
            query = query.filter(Match.odds.has())
        
        matches = query.all()
        print(f"DEBUG: Found {len(matches)} matches in DB.")
        
        # Build data list manually to preserve odds
        data = []
        for match in matches:
            # Skip if we need odds but don't have them
            if include_odds and not match.odds:
                # print(f"DEBUG: Skipping match {match.id} due to missing odds")
                continue
            
            row = {
                'home_recent_points': match.home_recent_points or 0,
                'away_recent_points': match.away_recent_points or 0,
                'home_goals_scored': match.home_goals_scored or 0,
                'home_goals_conceded': match.home_goals_conceded or 0,
                'away_goals_scored': match.away_goals_scored or 0,
                'away_goals_conceded': match.away_goals_conceded or 0,
                'home_attack_strength': match.home_attack_strength or 1.0,
                'away_attack_strength': match.away_attack_strength or 1.0,
                'home_xg': match.home_xg or 0,
                'away_xg': match.away_xg or 0,
                # Squad values
                'home_squad_value': match.home_squad_value or 300.0,
                'away_squad_value': match.away_squad_value or 300.0,
                'home_squad_avg_age': match.home_squad_avg_age or 26.5,
                'away_squad_avg_age': match.away_squad_avg_age or 26.5,
                # Advanced features (H2H, form, rest, streaks)
                'h2h_home_wins': match.h2h_home_wins or 0,
                'h2h_draws': match.h2h_draws or 0,
                'h2h_away_wins': match.h2h_away_wins or 0,
                'h2h_matches': match.h2h_matches or 0,
                'h2h_avg_goals': match.h2h_avg_goals or 0.0,
                'home_home_points': match.home_home_points or 0,
                'away_away_points': match.away_away_points or 0,
                'home_rest_days': match.home_rest_days or 7,
                'away_rest_days': match.away_rest_days or 7,
                'home_win_streak': match.home_win_streak or 0,
                'home_loss_streak': match.home_loss_streak or 0,
                'away_win_streak': match.away_win_streak or 0,
                'away_loss_streak': match.away_loss_streak or 0,
                'target': {'H': 0, 'D': 1, 'A': 2}.get(match.full_time_result, 1),
                'date': match.date,
                'league_id': match.league_id,
                'home_team_id': match.home_team_id,
                'away_team_id': match.away_team_id,
                # Placeholders for raw ratings (used for calculation, not training directly)
                'home_avg_rating': match.home_avg_rating or 0.0,
                'away_avg_rating': match.away_avg_rating or 0.0,
                'home_top_player_rating': match.home_top_player_rating or 0.0,
                'away_top_player_rating': match.away_top_player_rating or 0.0,
                'home_gk_rating': match.home_gk_rating or 0.0,
                'away_gk_rating': match.away_gk_rating or 0.0,
                'home_momentum_score': match.home_momentum_score or 0.0,
                'away_momentum_score': match.away_momentum_score or 0.0
            }
            
            # Add odds if requested
            if include_odds and match.odds:
                row['home_odds'] = match.odds.home_win
                row['draw_odds'] = match.odds.draw
                row['away_odds'] = match.odds.away_win
            
            data.append(row)
        
    finally:
        session.close()
    
    # Convert to DataFrame
    df = pd.DataFrame(data)
    
    # Feature columns (now 27 features!)
    # Feature columns
    features = [
        'home_recent_points', 'away_recent_points',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_attack_strength', 'away_attack_strength',
        'home_xg', 'away_xg',
        # Squad values
        'home_squad_value', 'away_squad_value',
        'home_squad_avg_age', 'away_squad_avg_age',
        # Advanced features
        'h2h_home_wins', 'h2h_draws', 'h2h_away_wins', 'h2h_matches', 'h2h_avg_goals',
        'home_home_points', 'away_away_points',
        'home_rest_days', 'away_rest_days',
        'home_win_streak', 'home_loss_streak', 'away_win_streak', 'away_loss_streak',
        'league_id',
        # Player Ratings (Phase 3.1)
        'home_recent_rating', 'away_recent_rating', 
        'home_recent_gk_rating', 'away_recent_gk_rating',
        'home_recent_top_rating', 'away_recent_top_rating',
        # Momentum (Phase 3.2)
        'home_recent_momentum', 'away_recent_momentum'
    ]

    # Calculate Rolling Averages for Ratings
    # 1. Create a melted dataframe of all team performances
    # Include Momentum
    
    print("DEBUG: Columns in df:", df.columns.tolist())
    
    # Safely select columns that exist
    
    # Safely select columns that exist
    base_cols = ['date', 'league_id']
    desired_cols = ['home_avg_rating', 'home_gk_rating', 'home_top_player_rating', 'home_momentum_score']
    existing_cols = [c for c in desired_cols if c in df.columns]
    
    # We must have date and league_id. If missing in df, we have deeper issues, but assume they exist if data loaded.
    home_stats = df[base_cols + existing_cols].copy()
    
    # Rename for generic processing
    rename_map_home = {
        'home_avg_rating': 'rating', 
        'home_gk_rating': 'gk_rating', 
        'home_top_player_rating': 'top_rating', 
        'home_momentum_score': 'momentum'
    }
    # Only rename cols that exist
    home_stats = home_stats.rename(columns={k: v for k,v in rename_map_home.items() if k in home_stats.columns})
    
    if len(data) > 0:
        home_stats['team_id'] = [m['home_team_id'] for m in data] 

    desired_cols_away = ['away_avg_rating', 'away_gk_rating', 'away_top_player_rating', 'away_momentum_score']
    existing_cols_away = [c for c in desired_cols_away if c in df.columns]
    
    away_stats = df[base_cols + existing_cols_away].copy()
    rename_map_away = {
        'away_avg_rating': 'rating',
        'away_gk_rating': 'gk_rating',
        'away_top_player_rating': 'top_rating',
        'away_momentum_score': 'momentum'
    }
    away_stats = away_stats.rename(columns={k: v for k,v in rename_map_away.items() if k in away_stats.columns})
    
    if len(data) > 0:
        away_stats['team_id'] = [m['away_team_id'] for m in data]

    all_stats = pd.concat([home_stats, away_stats]).sort_values('date')
    
    # Filter out games with 0 rating (missing data) BEFORE rolling
    all_stats['rating'] = all_stats['rating'].replace(0.0, np.nan)
    all_stats['gk_rating'] = all_stats['gk_rating'].replace(0.0, np.nan)
    all_stats['top_rating'] = all_stats['top_rating'].replace(0.0, np.nan)

    # 2. Calculate rolling means (Shift 1 to use PREVIOUS games only, Window=5)
    grouped = all_stats.groupby('team_id')
    
    all_stats['recent_rating'] = grouped['rating'].transform(lambda x: x.rolling(window=5, min_periods=1).mean().shift(1))
    all_stats['recent_gk_rating'] = grouped['gk_rating'].transform(lambda x: x.rolling(window=5, min_periods=1).mean().shift(1))
    all_stats['recent_top_rating'] = grouped['top_rating'].transform(lambda x: x.rolling(window=5, min_periods=1).mean().shift(1))
    all_stats['recent_momentum'] = grouped['momentum'].transform(lambda x: x.rolling(window=5, min_periods=1).mean().shift(1))

    # 3. Merge back to main DF
    # Efficient Merge Strategy:
    h_look = all_stats[['date', 'team_id', 'recent_rating', 'recent_gk_rating', 'recent_top_rating', 'recent_momentum']].rename(columns={
        'team_id': 'home_team_id',
        'recent_rating': 'home_recent_rating',
        'recent_gk_rating': 'home_recent_gk_rating',
        'recent_top_rating': 'home_recent_top_rating',
        'recent_momentum': 'home_recent_momentum'
    })
    
    a_look = all_stats[['date', 'team_id', 'recent_rating', 'recent_gk_rating', 'recent_top_rating', 'recent_momentum']].rename(columns={
        'team_id': 'away_team_id',
        'recent_rating': 'away_recent_rating',
        'recent_gk_rating': 'away_recent_gk_rating',
        'recent_top_rating': 'away_recent_top_rating',
        'recent_momentum': 'away_recent_momentum'
    })

    # Add team_ids to df for merging
    df['home_team_id'] = [m['home_team_id'] for m in data]
    df['away_team_id'] = [m['away_team_id'] for m in data]
    
    # Merge LEFT to keep all matches
    df = df.merge(h_look, on=['date', 'home_team_id'], how='left')
    df = df.merge(a_look, on=['date', 'away_team_id'], how='left')
    
    # Fill remaining NaNs (first games or missing history) with defaults
    df = df.fillna({
        'home_recent_rating': 6.8, 'away_recent_rating': 6.8,
        'home_recent_gk_rating': 6.5, 'away_recent_gk_rating': 6.5,
        'home_recent_top_rating': 7.5, 'away_recent_top_rating': 7.5,
        'home_recent_momentum': 400.0, 'away_recent_momentum': 400.0
    })
    
    # Ensure all feature columns exist and are numeric
    for col in features:
        if col not in df.columns:
            df[col] = 0
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    if include_odds:
        # Extract odds into separate DataFrame
        odds_df = df[['home_odds', 'draw_odds', 'away_odds']].copy()
        # Return features and date separately
        return df[features], df['target'], odds_df, df['date']
    
    return df[features], df['target'], df['date']


def train_model():
    X, y, dates = load_training_data()
    
    if len(X) < 100:
        print("Not enough data to train.")
        return None

    # Time Series Split Validation
    tscv = TimeSeriesSplit(n_splits=5)
    log_losses = []
    
    print("Starting Walk-Forward Validation...")
    
    model = xgb.XGBClassifier(
        objective='multi:softprob',
        eval_metric='mlogloss',
        n_estimators=500,
        max_depth=8,
        learning_rate=0.037,
        min_child_weight=3,
        subsample=0.710,
        colsample_bytree=0.766,
        gamma=0.468,
        reg_lambda=0.051,
        reg_alpha=0.205,
        use_label_encoder=False
    )

    for train_index, test_index in tscv.split(X):
        X_train, X_test = X.iloc[train_index], X.iloc[test_index]
        y_train, y_test = y.iloc[train_index], y.iloc[test_index]
        
        model.fit(X_train, y_train)
        probs = model.predict_proba(X_test)
        loss = log_loss(y_test, probs)
        log_losses.append(loss)
        print(f"Split Log Loss: {loss:.4f}")
        
    print(f"Average Log Loss: {np.mean(log_losses):.4f}")
    
    # Retrain on ALL data
    model.fit(X, y)
    
    # Save using booster API (more compatible)
    booster = model.get_booster()
    booster.save_model(MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")
    return model

def softmax(x, axis=1):
    """Numerically stable softmax"""
    exp_x = np.exp(x - np.max(x, axis=axis, keepdims=True))
    return exp_x / np.sum(exp_x, axis=axis, keepdims=True)

def profit_weighted_objective_factory(odds_array):
    """
    Factory function that creates a custom objective with odds data baked in.
    
    Args:
        odds_array: numpy array of shape (n_samples, 3) containing odds
    
    Returns:
        A function(preds, dtrain) suitable for XGBoost custom objective
    """
    def profit_weighted_objective(preds, dtrain):
        """
        Custom XGBoost objective function optimized for betting profit.
        
        Standard cross-entropy treats all misclassifications equally.
        This function weights errors by their profit impact:
        - Missing a high-odds bet (big profit opportunity) = large penalty
        - Missing a low-odds bet (small profit opportunity) = small penalty
        
        Args:
            preds: Raw predictions from XGBoost (N*3 values, logits)
            dtrain: DMatrix containing labels
        
        Returns:
            grad, hess: Gradients and Hessians for XGBoost optimizer
        """
        labels = dtrain.get_label().astype(int)  # Actual outcomes (0=H, 1=D, 2=A)
        n_samples = len(labels)
        n_classes = 3
        
        # Use odds from closure
        odds = odds_array
        
        # Reshape predictions and apply softmax
        preds_matrix = preds.reshape(n_samples, n_classes)
        probs = softmax(preds_matrix, axis=1)
        
        # Calculate profit weights for each sample
        # Weight by the odds of the TRUE outcome (higher odds = more important to get right)
        weights = np.zeros(n_samples)
        for i in range(n_samples):
            true_class = labels[i]
            true_odds = odds[i, true_class]
            # Weight = (odds - 1) with minimum floor
            weights[i] = max(true_odds - 1.0, 0.1)
        
        # Calculate gradients (derivative of weighted cross-entropy)
        grad = np.zeros((n_samples, n_classes))
        for i in range(n_samples):
            true_class = labels[i]
            for c in range(n_classes):
                if c == true_class:
                    # For correct class: gradient pushes toward higher probability
                    grad[i, c] = -weights[i] * (1.0 - probs[i, c])
                else:
                    # For incorrect classes: gradient pushes toward lower probability
                    grad[i, c] = weights[i] * probs[i, c]
        
        # Calculate hessians (second derivative, diagonal approximation)
        hess = np.zeros((n_samples, n_classes))
        for i in range(n_samples):
            for c in range(n_classes):
                # Hessian for softmax: p(c) * (1 - p(c)) * weight
                hess[i, c] = weights[i] * probs[i, c] * (1.0 - probs[i, c]) + 1e-6  # Add epsilon for stability
        
        return grad.flatten(), hess.flatten()
    
    return profit_weighted_objective

def train_model_with_profit_loss():
    """
    Train XGBoost model with profit-weighted custom objective.
    
    This optimizes for betting profit instead of classification accuracy.
    Returns a model that prioritizes predictions where it can make the most money.
    """
    X, y, odds_df, dates = load_training_data(include_odds=True)
    
    if len(X) < 100:
        print("Not enough data to train.")
        return None
    
    print(f"Training profit-optimized model on {len(X)} samples...")
    
    # Create DMatrix
    dtrain = xgb.DMatrix(X, label=y)
    
    # Create custom objective with odds
    custom_obj = profit_weighted_objective_factory(odds_df.values)
    
    # XGBoost parameters
    params = {
        'max_depth': 4,
        'learning_rate': 0.05,  # Lower learning rate for custom objective
        'num_class': 3,
        'tree_method': 'hist',  # Faster training
        'eval_metric': 'mlogloss'  # For monitoring (not used in optimization)
    }
    
    print("Training with profit-weighted objective...")
    model = xgb.train(
        params,
        dtrain,
        num_boost_round=200,
        obj=custom_obj,  # Custom objective from factory!
        verbose_eval=20
    )
    
    os.makedirs(MODELS_DIR, exist_ok=True)
    model_path = os.path.join(MODELS_DIR, 'model_profit_weighted.json')
    model.save_model(model_path)
    print(f"\n✅ Profit-optimized model saved to {model_path}")
    
    return model

def predict_proba_async(home_odds, draw_odds, away_odds, **features):
    # This matches the signature expected by main.py
    # Features comes as kwargs. We need to frame them into DF or DMatrix
    # For speed/simplicity:
    
    bst = xgb.Booster()
    
    
    # Priority 1: Specialist Model
    specialist_path = os.path.join(MODELS_DIR, "model_pl_specialist.json")
    actual_path = MODEL_PATH
    
    if os.path.exists(specialist_path):
        actual_path = specialist_path
    
    if not os.path.exists(actual_path):
        return None
        
    bst.load_model(actual_path)
    
    # Map kwargs to feature list order from training
    feature_names = [
        'home_recent_points', 'away_recent_points',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_attack_strength', 'away_attack_strength',
        'home_xg', 'away_xg',
        # Squad values (4)
        'home_squad_value', 'away_squad_value',
        'home_squad_avg_age', 'away_squad_avg_age',
        # Advanced features (20)
        'h2h_home_wins', 'h2h_draws', 'h2h_away_wins', 'h2h_matches', 'h2h_avg_goals',
        'home_home_points', 'away_away_points',
        'home_rest_days', 'away_rest_days',
        'home_win_streak', 'home_loss_streak', 'away_win_streak', 'away_loss_streak',
        
        # Environmental & Contextual features (7) - Phase 4
        'match_temperature', 'match_precipitation', 'match_wind_speed',
        'travel_distance', 'climate_shock',
        'is_derby', 'is_cup_match',
        # Player Ratings & Momentum (8 new features)
        'home_recent_rating', 'away_recent_rating', 
        'home_recent_gk_rating', 'away_recent_gk_rating',
        'home_recent_top_rating', 'away_recent_top_rating',
        'home_recent_momentum', 'away_recent_momentum'
    ]
    
    row = []
    for f in feature_names:
        row.append(features.get(f, 0)) # Default 0 if missing
        
    dmatrix = xgb.DMatrix([row], feature_names=feature_names)
    preds = bst.predict(dmatrix) # Returns [[p_H, p_D, p_A]]
    
    # preds is numpy array
    p = preds[0]
    return {'H': float(p[0]), 'D': float(p[1]), 'A': float(p[2])}

def predict_row(model, *args):
    # Legacy wrapper if needed
    pass
