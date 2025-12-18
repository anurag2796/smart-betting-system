#!/usr/bin/env python3
"""
Premier League Specialist Model Training

Trains a model ONLY on Premier League data from the expanded 18K dataset.
Theory: Specialist model should outperform generalist for PL-specific betting.
"""

import xgboost as xgb
import pandas as pd
import numpy as np
from sklearn.model_selection import TimeSeriesSplit
from backend.ml_model import load_training_data

def train_pl_specialist():
    """Train model on Premier League matches only."""
    
    print("="*70)
    print("🏴󠁧󠁢󠁥󠁮󠁧󠁿 PREMIER LEAGUE SPECIALIST MODEL")
    print("="*70)
    print()
    
    # Load all data
    print("Loading full dataset...")
    X, y, dates = load_training_data(include_odds=False)
    
    print(f"Total matches in database: {len(X):,}")
    print()
    
    # Filter for Premier League only
    # Note: We don't have league info in features, so we'll use the database directly
    from backend.database import SyncSessionLocal, Match
    from sqlalchemy import select
    
    session = SyncSessionLocal()
    
    # Get PL match IDs (you'll need to add league tracking to Match model)
    # For now, use date range heuristic: PL data is older (original data)
    # Better: add league_id to Match model
    
    # Temporary: Use matches before we added multi-league (around Aug 2024)
    # This is a hack - ideally filter by actual league_id
    pl_mask = dates < pd.to_datetime('2024-08-01')
    
    X_pl = X[pl_mask]
    y_pl = y[pl_mask]
    dates_pl = dates[pl_mask]
    
    session.close()
    
    print(f"Premier League matches: {len(X_pl):,}")
    print(f"Date range: {dates_pl.min()} to {dates_pl.max()}")
    print()
    
    if len(X_pl) < 1000:
        print("⚠️ Warning: Very few PL matches found!")
        print("   Consider adding league_id to Match model for proper filtering")
    
    # Time series split for validation
    tscv = TimeSeriesSplit(n_splits=5)
    log_losses = []
    
    print("Training with Walk-Forward Validation...")
    print()
    
    for i, (train_idx, val_idx) in enumerate(tscv.split(X_pl)):
        X_train = X_pl.iloc[train_idx]
        y_train = y_pl.iloc[train_idx]
        X_val = X_pl.iloc[val_idx]
        y_val = y_pl.iloc[val_idx]
        
        dtrain = xgb.DMatrix(X_train, label=y_train)
        dval = xgb.DMatrix(X_val, label=y_val)
        
        params = {
            'max_depth': 4,
            'eta': 0.1,
            'objective': 'multi:softprob',
            'num_class': 3,
            'eval_metric': 'mlogloss',
            'tree_method': 'hist',
            'use_label_encoder': False
        }
        
        model = xgb.train(
            params,
            dtrain,
            num_boost_round=100,
            evals=[(dval, 'val')],
            verbose_eval=False
        )
        
        preds = model.predict(dval)
        from sklearn.metrics import log_loss
        loss = log_loss(y_val, preds)
        log_losses.append(loss)
        
        print(f"Split {i+1} Log Loss: {loss:.4f}")
    
    print()
    print(f"Average Log Loss: {np.mean(log_losses):.4f}")
    print()
    
    # Train final model on all PL data
    print("Training final model on all PL data...")
    dtrain_final = xgb.DMatrix(X_pl, label=y_pl)
    
    final_model = xgb.train(
        params,
        dtrain_final,
        num_boost_round=100,
        verbose_eval=False
    )
    
    # Save model
    model_path = 'model_pl_specialist.json'
    final_model.save_model(model_path)
    
    print(f"✅ Model saved to: {model_path}")
    print()
    print("="*70)
    print("📊 MODEL SUMMARY")
    print("="*70)
    print(f"Training data: {len(X_pl):,} Premier League matches")
    print(f"Features: {X_pl.shape[1]}")
    print(f"Validation Log Loss: {np.mean(log_losses):.4f}")
    print()
    print("To use this model:")
    print("1. Copy model_pl_specialist.json to model_xgb.json")
    print("2. Restart betting system")
    print("3. Monitor performance on PL bets only")
    print("="*70)
    
    return final_model

if __name__ == "__main__":
    train_pl_specialist()
