#!/usr/bin/env python3
"""
Premier League Specialist Model Training

Trains a model ONLY on Premier League data from the expanded 18K dataset.
Theory: Specialist model should outperform generalist for PL-specific betting.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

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
    
    # Filter for Premier League only (League ID 39)
    print("Filtering for Premier League (ID: 39)...")
    
    if 'league_id' in X.columns:
        pl_mask = X['league_id'] == 39
        
        # Verify we found matches
        if pl_mask.sum() == 0:
            print("⚠️ Warning: No PL matches found with league_id=39")
            # Fallback to date heuristic for safety? 
            # No, we just backfilled. If 0, something is wrong with backfill or load.
            print("   Check if backfill_league_ids.py ran successfully")
    else:
        print("⚠️ Error: league_id not in features! Update load_training_data first.")
        return
    
    X_pl = X[pl_mask].drop(columns=['league_id']) # Drop id before training
    y_pl = y[pl_mask]
    dates_pl = dates[pl_mask]
    

    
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
        
        from backend.device_utils import get_xgboost_device_params
        device_params = get_xgboost_device_params()
        
        params = {
            'max_depth': 8,
            'eta': 0.037,
            'objective': 'multi:softprob',
            'num_class': 3,
            'eval_metric': 'mlogloss',
            'min_child_weight': 3,
            'subsample': 0.710,
            'colsample_bytree': 0.766,
            'gamma': 0.468,
            'lambda': 0.051,
            'alpha': 0.205,
            'use_label_encoder': False
        }
        # Merge device params
        params.update(device_params)
        print(f"Training with device: {params.get('device', 'cpu')} ({params.get('tree_method', 'auto')})")
        
        model = xgb.train(
            params,
            dtrain,
            num_boost_round=500,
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
        num_boost_round=500,
        verbose_eval=False
    )
    
    # Save model
    model_path = 'models/model_pl_specialist.json'
    final_model.save_model(model_path)
    
    print(f"✅ Model saved to: {model_path}")
    
    # --- ANALYTICS LOGGING ---
    print("\n📝 Logging training run to database...")
    from backend.database import SyncSessionLocal, ModelVersion, FeatureImportance
    import json
    
    session = SyncSessionLocal()
    try:
        # Get feature importance
        fscore = final_model.get_score(importance_type='gain')
        # Map back to feature names? XGB use f0, f1... unless feature_names set.
        # We didn't set feature_names on DMatrix explicitly in final train (X_pl has columns though).
        # Let's map manually to be safe or rely on XGB feature names if available.
        # Actually, X_pl is DataFrame, so feature names are preserved.
        
        # Create Version
        version = ModelVersion(
            model_type="xgb_pl_specialist",
            hyperparameters=json.dumps(params),
            training_dataset_size=len(X_pl),
            validation_log_loss=float(np.mean(log_losses))
        )
        session.add(version)
        session.commit()
        
        # Create Feature Importances
        # Note: get_score returns dict {feature_name: score}
        for fname, score in fscore.items():
            fi = FeatureImportance(
                model_version_id=version.id,
                feature_name=fname,
                importance_score=float(score)
            )
            session.add(fi)
        
        session.commit()
        print(f"✅ Logged Model Version ID: {version.id}")
        
    except Exception as e:
        print(f"⚠️ Error logging to DB: {e}")
    finally:
        session.close()
    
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
