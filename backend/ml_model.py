import xgboost as xgb
import pandas as pd
import numpy as np
from sklearn.metrics import log_loss, brier_score_loss
from sklearn.model_selection import TimeSeriesSplit
from .database import SyncSessionLocal, Match, Odds
import pickle
import os

MODEL_PATH = "model_xgb.json"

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
        
        # Build data list manually to preserve odds
        data = []
        for match in matches:
            # Skip if we need odds but don't have them
            if include_odds and not match.odds:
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
                'target': {'H': 0, 'D': 1, 'A': 2}.get(match.full_time_result, 1),
                'date': match.date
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
    
    # Feature columns
    features = [
        'home_recent_points', 'away_recent_points',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_attack_strength', 'away_attack_strength',
        'home_xg', 'away_xg'
    ]
    
    # Ensure all feature columns exist and are numeric
    for col in features:
        if col not in df.columns:
            df[col] = 0
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    if include_odds:
        # Extract odds into separate DataFrame
        odds_df = df[['home_odds', 'draw_odds', 'away_odds']].copy()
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
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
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
    model.save_model(MODEL_PATH)
    print("Model saved.")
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
    
    model_path = 'model_profit_weighted.json'
    model.save_model(model_path)
    print(f"\n✅ Profit-optimized model saved to {model_path}")
    
    return model

def predict_proba_async(home_odds, draw_odds, away_odds, **features):
    # This matches the signature expected by main.py
    # Features comes as kwargs. We need to frame them into DF or DMatrix
    # For speed/simplicity:
    
    bst = xgb.Booster()
    if not os.path.exists(MODEL_PATH):
        return None
        
    bst.load_model(MODEL_PATH)
    
    # Map kwargs to feature list order from training
    feature_names = [
        'home_recent_points', 'away_recent_points',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_attack_strength', 'away_attack_strength',
        'home_xg', 'away_xg'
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
