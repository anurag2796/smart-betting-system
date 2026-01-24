#!/usr/bin/env python3
"""
Hyperparameter Tuning for Smart Bets Model
Uses Optuna to optimize XGBoost parameters for maximum Log Loss / Accuracy.
"""
import optuna
import xgboost as xgb
import numpy as np
import pandas as pd
from backend.ml_model import load_training_data
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import log_loss, accuracy_score
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def objective(trial):
    # Load data (cached ideally, but here we load once globally to save time)
    global X, y
    
    # Define hyperparameter search space
    params = {
        'max_depth': trial.suggest_int('max_depth', 3, 10),
        'min_child_weight': trial.suggest_int('min_child_weight', 1, 7),
        'eta': trial.suggest_float('eta', 0.01, 0.3),
        'subsample': trial.suggest_float('subsample', 0.6, 1.0),
        'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
        'gamma': trial.suggest_float('gamma', 0.0, 0.5),
        'lambda': trial.suggest_float('lambda', 0.0, 1.0),
        'alpha': trial.suggest_float('alpha', 0.0, 1.0),
        # Fixed params
        'objective': 'multi:softprob',
        'num_class': 3,
        'eval_metric': 'mlogloss',
        'tree_method': 'hist',
        'verbosity': 0
    }
    
    # 5-Fold Time Series Split
    tscv = TimeSeriesSplit(n_splits=5)
    scores = []
    
    for train_idx, val_idx in tscv.split(X):
        X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
        
        dtrain = xgb.DMatrix(X_train, label=y_train)
        dval = xgb.DMatrix(X_val, label=y_val)
        
        # Train with early stopping
        model = xgb.train(
            params, 
            dtrain, 
            num_boost_round=500,
            evals=[(dval, 'val')],
            early_stopping_rounds=20,
            verbose_eval=False
        )
        
        preds = model.predict(dval)
        loss = log_loss(y_val, preds)
        scores.append(loss)
        
    return np.mean(scores)

if __name__ == "__main__":
    print("🚀 Starting Hyperparameter Tuning (Optuna)...")
    
    # Load data globally for the worker tasks
    print("Loading data...")
    X, y, dates = load_training_data(include_odds=False)
    print(f"Loaded {len(X)} samples.")
    
    # Create study
    study = optuna.create_study(direction="minimize")
    
    # Run optimization (e.g., 20 trials for demo/speed, user can increase)
    print("Running optimization (20 trials)...")
    study.optimize(objective, n_trials=20)
    
    print("\n✅ Optimization Complete!")
    print("Best Params:", study.best_params)
    print("Best Log Loss:", study.best_value)
    
    # Save best params
    with open("best_hyperparameters.json", "w") as f:
        json.dump(study.best_params, f, indent=4)
        
    print("Saved to best_hyperparameters.json")
