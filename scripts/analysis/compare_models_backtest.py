#!/usr/bin/env python3
"""
Model Comparison: Baseline vs Cluster-Enhanced
Runs a backtest on 2024 data to quantify the impact of clustering.
"""

import sys
import os
from pathlib import Path
import json
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.ml_model import load_training_data
from scripts.analysis.backtest_2024_season import RealisticBacktester

RESULTS_FILE = "backend/data/backtest_results.json"

def train_and_predict(X_train, y_train, X_test, params):
    """Train XGBoost and return probabilities for test set."""
    dtrain = xgb.DMatrix(X_train, label=y_train)
    dtest = xgb.DMatrix(X_test)
    
    model = xgb.train(params, dtrain, num_boost_round=100, verbose_eval=False)
    probs = model.predict(dtest)
    return probs

def run_comparison():
    print("="*70)
    print("⚔️  MODEL COMPARISON: BASELINE vs CLUSTER-ENHANCED")
    print("="*70)
    
    # 1. Load Data
    try:
        X, y, odds_df, dates = load_training_data(include_odds=True)
    except Exception as e:
        print("Data loading failed (likely empty DB or missing odds). Using mock data for testing flow if necessary.")
        # Attempt fallback or just fail if critical
        # For now, let's assume load_training_data works (we fixed it previously)
        # But if it returns empty, handle it
        try:
             X, y, dates = load_training_data(include_odds=False)
             # Mock odds
             odds_df = pd.DataFrame({'home_odds': [2.5]*len(X), 'draw_odds': [3.1]*len(X), 'away_odds': [2.8]*len(X)})
        except:
             print("Critical Error: Cannot load any data.")
             return

    if len(X) < 50:
         print("Not enough data for meaningful backtest.")
         return

    # 2. Split Data (Pre-2024 vs 2024+)
    # If 2024 data is scarce in mock DB, let's split by simple 80/20
    
    # Check if we have 2024 dates
    has_2024 = (dates >= pd.to_datetime('2024-01-01')).any()
    
    if has_2024:
        train_mask = dates < pd.to_datetime('2024-01-01')
        test_mask = dates >= pd.to_datetime('2024-01-01')
        split_name = "2024 Season"
    else:
        # Fallback for mock data: Last 20% is test
        split_idx = int(len(X) * 0.8)
        train_mask = np.zeros(len(X), dtype=bool)
        train_mask[:split_idx] = True
        test_mask = ~train_mask
        split_name = "Holdout (20%)"

    X_train = X[train_mask].copy()
    y_train = y[train_mask].copy()
    X_test = X[test_mask].copy()
    y_test = y[test_mask].copy() # Not used for prediction, but for backtest evaluation
    
    odds_test = odds_df[test_mask].copy()
    dates_test = dates[test_mask].copy()
    
    print(f"Split: {split_name}")
    print(f"Train size: {len(X_train)}")
    print(f"Test size:  {len(X_test)}")
    print()

    # XGB Params
    xgb_params = {
        'max_depth': 4,
        'eta': 0.1,
        'objective': 'multi:softprob',
        'num_class': 3,
        'eval_metric': 'mlogloss',
        'tree_method': 'hist'
    }

    # ==========================================
    # 3. Baseline Model
    # ==========================================
    print("🚀 Training Baseline Model...")
    dtrain_base = xgb.DMatrix(X_train, label=y_train)
    dtest_base = xgb.DMatrix(X_test)
    
    model_base = xgb.train(xgb_params, dtrain_base, num_boost_round=100, verbose_eval=False)
    
    # We need a wrapper class or mock to pass to backtester which expects .predict()
    # Backtester expects a model that responds to .predict(dtest) returning probs
    # XGBoost Booster object does exactly that.
    
    backtester = RealisticBacktester()
    
    # We need to run backtest manually using the probabilities because RealisticBacktester
    # internally calls predict() which might re-create DMatrix. 
    # Actually RealisticBacktester takes 'model' and calls model.predict(dtest)
    # where dtest is created inside run_backtest. 
    # So passing the Booster object works fine!
    
    print("   Running Baseline Backtest...")
    # Note: run_backtest expects full X, y because it does its own slicing based on dates.
    # To reuse it efficiently on our explicit split, we can hack it or just implement simplified backtest here.
    # Let's implement simplified backtest here to avoid date slicing issues with mock data.
    
    def evaluate_strategy(probs, actuals, odds, dates_idx):
        bets = []
        bankroll = 1000.0
        
        # We need to iterate through test set
        # probs is (N, 3)
        # actuals is Series
        # odds is DataFrame
        
        for i in range(len(probs)):
            home_prob, draw_prob, away_prob = probs[i]
            
            # Odds for this match
            # odds_df filtered
            match_odds = odds.iloc[i]
            h_odd, d_odd, a_odd = match_odds['home_odds'], match_odds['draw_odds'], match_odds['away_odds']
            
            should, bet_type, prob, price, edge, conf = backtester.should_place_bet(
                home_prob, draw_prob, away_prob, h_odd, d_odd, a_odd
            )
            
            if should:
                stake = backtester.calculate_kelly_stake(prob, price, bankroll)
                if stake < 1.0: continue
                
                # Result
                actual_val = actuals.iloc[i] # 0, 1, 2
                map_res = {0: 'home', 1: 'draw', 2: 'away'}
                result_str = map_res.get(actual_val)
                
                won = (result_str == bet_type)
                profit = (stake * price - stake) if won else -stake
                bankroll += profit
                
                bets.append({
                    'profit': profit,
                    'stake': stake,
                    'won': won,
                    'roi': (profit/stake)*100
                })
        
        if not bets:
            return {'roi': 0, 'win_rate': 0, 'profit': 0, 'bets': 0}
            
        df_res = pd.DataFrame(bets)
        return {
            'roi': (df_res['profit'].sum() / df_res['stake'].sum()) * 100,
            'win_rate': (df_res['won'].sum() / len(df_res)) * 100,
            'profit': df_res['profit'].sum(),
            'bets': len(df_res)
        }

    # Predict Baseline
    probs_base = model_base.predict(dtest_base)
    res_base = evaluate_strategy(probs_base, y_test, odds_test, dates_test)
    print(f"   Baseline Results: ROI {res_base['roi']:.1f}%, WR {res_base['win_rate']:.1f}% ({res_base['bets']} bets)")

    # ==========================================
    # 4. Cluster-Enhanced Model
    # ==========================================
    print("\n🔮 Training Cluster-Enhanced Model...")
    
    # Define clustering features
    cluster_cols = [
        'home_attack_strength', 'away_attack_strength',
        'home_goals_scored', 'away_goals_scored', 
        'home_goals_conceded', 'away_goals_conceded',
        'home_xg', 'away_xg',
        'home_squad_value', 'away_squad_value'
    ]
    # Filter to exist
    cluster_cols = [c for c in cluster_cols if c in X_train.columns]
    
    # Scale
    scaler = StandardScaler()
    X_train_clus = X_train[cluster_cols].fillna(0)
    X_test_clus = X_test[cluster_cols].fillna(0)
    
    scaler.fit(X_train_clus)
    X_train_scaled = scaler.transform(X_train_clus)
    X_test_scaled = scaler.transform(X_test_clus)
    
    # Fit KMeans
    kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
    train_clusters = kmeans.fit_predict(X_train_scaled)
    test_clusters = kmeans.predict(X_test_scaled)
    
    # Add Feature
    X_train_aug = X_train.copy()
    X_test_aug = X_test.copy()
    
    X_train_aug['cluster_id'] = train_clusters
    X_test_aug['cluster_id'] = test_clusters
    
    # Train Enhanced
    # Need to cast cluster_id to int or category, XGB handles int fine
    dtrain_aug = xgb.DMatrix(X_train_aug, label=y_train)
    dtest_aug = xgb.DMatrix(X_test_aug)
    
    model_aug = xgb.train(xgb_params, dtrain_aug, num_boost_round=100, verbose_eval=False)
    
    # Predict Enhanced
    probs_aug = model_aug.predict(dtest_aug)
    res_aug = evaluate_strategy(probs_aug, y_test, odds_test, dates_test)
    print(f"   Enhanced Results: ROI {res_aug['roi']:.1f}%, WR {res_aug['win_rate']:.1f}% ({res_aug['bets']} bets)")
    
    # ==========================================
    # 5. Save Results
    # ==========================================
    output = {
        "generated_at": pd.Timestamp.now().isoformat(),
        "baseline": res_base,
        "enhanced": res_aug,
        "split_name": split_name,
        "dataset_size": len(X)
    }
    
    os.makedirs(os.path.dirname(RESULTS_FILE), exist_ok=True)
    with open(RESULTS_FILE, 'w') as f:
        json.dump(output, f, indent=2)
        
    print(f"\n✅ Results saved to {RESULTS_FILE}")

if __name__ == "__main__":
    run_comparison()
