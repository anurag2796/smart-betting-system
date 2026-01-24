
"""
Validate New Model Features (Ratings + Momentum).
Trains the PL Specialist model and checks feature importance.
"""
from backend.ml_model import load_training_data
import xgboost as xgb
import pandas as pd
import numpy as np
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import log_loss

def validate():
    print("🚀 Loading data with NEW FEATURES (Ratings + Momentum)...")
    X, y, dates = load_training_data(include_odds=False)
    
    # Check if new columns are populated (non-zero/non-default) behavior
    print("\n🔍 Feature Inspection:")
    new_cols = ['home_recent_rating', 'home_recent_momentum', 'home_recent_gk_rating']
    for col in new_cols:
        if col in X.columns:
            non_default = X[col][X[col] != 6.8][X[col] != 400.0]
            print(f"  - {col}: {len(non_default)} non-default values out of {len(X)}")
            print(f"    Mean: {X[col].mean():.2f}, Max: {X[col].max():.2f}")
        else:
            print(f"  ❌ Missing column: {col}")

    # Train Model
    print("\n🏋️ Training Validation Model...")
    tscv = TimeSeriesSplit(n_splits=3)
    
    params = {
        'max_depth': 6,
        'learning_rate': 0.05,
        'objective': 'multi:softprob',
        'num_class': 3,
        'eval_metric': 'mlogloss'
    }
    
    for i, (train_idx, val_idx) in enumerate(tscv.split(X)):
        X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
        
        model = xgb.XGBClassifier(**params)
        model.fit(X_train, y_train)
        
        loss = log_loss(y_val, model.predict_proba(X_val))
        print(f"  Split {i+1} Log Loss: {loss:.4f}")
        
    # Feature Importance
    print("\n📊 Top 10 Feature Importance:")
    model.fit(X, y)
    imp = pd.Series(model.feature_importances_, index=X.columns).sort_values(ascending=False)
    print(imp.head(10))

if __name__ == "__main__":
    validate()
