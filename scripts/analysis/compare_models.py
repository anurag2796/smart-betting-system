#!/usr/bin/env python3
"""
Model Comparison Script
Compares baseline model vs enriched model on 2024-25 season data.
Analyzes feature importance and performance metrics.
"""

import sys
from pathlib import Path
import json
import pandas as pd
import numpy as np
from datetime import datetime
from sklearn.metrics import log_loss, accuracy_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.ml_model import load_training_data
from backend.database import SyncSessionLocal, Match
import xgboost as xgb

def load_2024_25_data():
    """Load 2024-25 season data for validation."""
    session = SyncSessionLocal()
    try:
        # Get matches from 2024-25 season
        matches = session.query(Match).filter(
            Match.date >= '2024-08-01'
        ).all()
        
        data = []
        for match in matches:
            if match.full_time_result not in ['H', 'D', 'A']:
                continue
                
            row = {
                'home_recent_points': match.home_recent_points or 0,
                'away_recent_points': match.away_recent_points or 0,
                'home_goals_scored': match.home_goals_scored or 0,
                'away_goals_scored': match.away_goals_scored or 0,
                'home_goals_conceded': match.home_goals_conceded or 0,
                'away_goals_conceded': match.away_goals_conceded or 0,
                'home_attack_strength': match.home_attack_strength or 1.0,
                'away_attack_strength': match.away_attack_strength or 1.0,
                'home_xg': match.home_xg or 0.0,
                'away_xg': match.away_xg or 0.0,
                'home_squad_value': match.home_squad_value or 0.0,
                'away_squad_value': match.away_squad_value or 0.0,
                'home_squad_avg_age': match.home_squad_avg_age or 0.0,
                'away_squad_avg_age': match.away_squad_avg_age or 0.0,
                'h2h_home_wins': match.h2h_home_wins or 0,
                'h2h_draws': match.h2h_draws or 0,
                'h2h_away_wins': match.h2h_away_wins or 0,
                'h2h_matches': match.h2h_matches or 0,
                'h2h_avg_goals': match.h2h_avg_goals or 0.0,
                'home_home_points': match.home_home_points or 0,
                'away_away_points': match.away_away_points or 0,
                'home_rest_days': match.home_rest_days or 0,
                'away_rest_days': match.away_rest_days or 0,
                'home_win_streak': match.home_win_streak or 0,
                'home_loss_streak': match.home_loss_streak or 0,
                'away_win_streak': match.away_win_streak or 0,
                'away_loss_streak': match.away_loss_streak or 0,
                # NEW CONTEXT FEATURES
                'match_temperature': match.match_temperature or 15.0,
                'match_precipitation': match.match_precipitation or 0.0,
                'match_wind_speed': match.match_wind_speed or 15.0,
                'travel_distance': match.travel_distance or 200.0,
                'climate_shock': match.climate_shock or 0.0,
                'is_derby': 1 if match.is_derby else 0,
                'match_importance': match.match_importance or 5.0,
                'referee_home_bias': match.referee_home_bias or 0.0,
                # Target
                'target': 0 if match.full_time_result == 'H' else (1 if match.full_time_result == 'D' else 2),
                'date': match.date
            }
            data.append(row)
        
        return pd.DataFrame(data)
    finally:
        session.close()

def compare_models():
    """Compare baseline vs enriched model on 2024-25 season."""
    print("="*70)
    print("🔬 MODEL COMPARISON - 2024-25 Season Validation")
    print("="*70)
    
    # Load test data
    print("\nLoading 2024-25 season data...")
    df_test = load_2024_25_data()
    print(f"Test set: {len(df_test)} matches\n")
    
    if len(df_test) == 0:
        print("⚠️ No 2024-25 season data found!")
        return
    
    # Baseline features (without context)
    baseline_features = [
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
        'home_win_streak', 'home_loss_streak', 'away_win_streak', 'away_loss_streak'
    ]
    
    # Enriched features (with context)
    enriched_features = baseline_features + [
        'match_temperature', 'match_precipitation', 'match_wind_speed',
        'travel_distance', 'climate_shock',
        'is_derby', 'match_importance', 'referee_home_bias'
    ]
    
    y_test = df_test['target'].values
    
    # If baseline model exists, load it
    baseline_model_path = Path('models/model_baseline.json')
    if baseline_model_path.exists():
        print("📊 Evaluating BASELINE model (without context)...")
        baseline_model = xgb.Booster()
        baseline_model.load_model(str(baseline_model_path))
        
        X_test_baseline = df_test[baseline_features].fillna(0).values
        dtest_baseline = xgb.DMatrix(X_test_baseline)
        y_pred_baseline = baseline_model.predict(dtest_baseline)
        y_pred_class_baseline = np.argmax(y_pred_baseline, axis=1)
        
        baseline_logloss = log_loss(y_test, y_pred_baseline)
        baseline_acc = accuracy_score(y_test, y_pred_class_baseline)
        
        print(f"   Log Loss: {baseline_logloss:.4f}")
        print(f"   Accuracy: {baseline_acc:.4f}\n")
    else:
        print("⚠️ Baseline model not found. Skipping baseline evaluation.\n")
        baseline_logloss = None
        baseline_acc = None
    
    # Load enriched model
    print("🚀 Evaluating ENRICHED model (with context)...")
    enriched_model = xgb.Booster()
    enriched_model.load_model('models/model_xgb.json')
    
    X_test_enriched = df_test[enriched_features].fillna(0).values
    dtest_enriched = xgb.DMatrix(X_test_enriched, feature_names=enriched_features)
    y_pred_enriched = enriched_model.predict(dtest_enriched)
    y_pred_class_enriched = np.argmax(y_pred_enriched, axis=1)
    
    enriched_logloss = log_loss(y_test, y_pred_enriched)
    enriched_acc = accuracy_score(y_test, y_pred_class_enriched)
    
    print(f"   Log Loss: {enriched_logloss:.4f}")
    print(f"   Accuracy: {enriched_acc:.4f}\n")
    
    # Feature Importance Analysis
    print("="*70)
    print("📈 FEATURE IMPORTANCE ANALYSIS")
    print("="*70)
    
    importance = enriched_model.get_score(importance_type='gain')
    
    # Convert to DataFrame and sort
    importance_df = pd.DataFrame([
        {'feature': feat, 'importance': importance.get(f'f{i}', 0)}
        for i, feat in enumerate(enriched_features)
    ]).sort_values('importance', ascending=False)
    
    print("\nTop 15 Most Important Features:")
    for idx, row in importance_df.head(15).iterrows():
        bar = '█' * int(row['importance'] / importance_df['importance'].max() * 40)
        print(f"  {row['feature']:25s}: {bar} {row['importance']:.1f}")
    
    # Check context feature ranks
    context_features = [
       'match_temperature', 'match_precipitation', 'match_wind_speed',
        'travel_distance', 'climate_shock',
        'is_derby', 'match_importance', 'referee_home_bias'
    ]
    
    print("\n" + "="*70)
    print("🎯 CONTEXT FEATURE RANKINGS")
    print("="*70)
    for feat in context_features:
        rank = importance_df[importance_df['feature'] == feat].index[0] + 1
        imp = importance_df[importance_df['feature'] == feat]['importance'].values[0]
        print(f"  {feat:25s}: Rank #{rank:2d} (importance: {imp:.1f})")
    
    # Comparison Summary
    print("\n" + "="*70)
    print("📊 COMPARISON SUMMARY")
    print("="*70)
    
    if baseline_logloss:
        improvement_logloss = ((baseline_logloss - enriched_logloss) / baseline_logloss) * 100
        improvement_acc = ((enriched_acc - baseline_acc) / baseline_acc) * 100
        
        print(f"\nLog Loss:")
        print(f"  Baseline:  {baseline_logloss:.4f}")
        print(f"  Enriched:  {enriched_logloss:.4f}")
        print(f"  Change:    {improvement_logloss:+.2f}%")
        
        print(f"\nAccuracy:")
        print(f"  Baseline:  {baseline_acc:.4f}")
        print(f"  Enriched:  {enriched_acc:.4f}")
        print(f"  Change:    {improvement_acc:+.2f}%")
        
        if improvement_logloss > 0:
            print(f"\n✅ ENRICHED MODEL WINS! ({improvement_logloss:.1f}% better)")
        else:
            print(f"\n⚠️  Baseline performed better")
    
    print(f"\n{'='*70}")
    print(f"Test set size: {len(df_test)} matches (2024-25 season)")
    print(f"Total features: {len(enriched_features)} (including 8 context features)")
    print(f"{'='*70}")
    
    # Save comparison report
    report = {
        'test_matches': len(df_test),
        'baseline': {
            'log_loss': baseline_logloss if baseline_logloss else None,
            'accuracy': baseline_acc if baseline_acc else None
        },
        'enriched': {
            'log_loss': float(enriched_logloss),
            'accuracy': float(enriched_acc)
        },
        'improvement': {
            'log_loss_pct': float(improvement_logloss) if baseline_logloss else None,
            'accuracy_pct': float(improvement_acc) if baseline_acc else None
        },
        'top_features': importance_df.head(15).to_dict('records')
    }
    
    with open('logs/model_comparison.json', 'w') as f:
        json.dump(report, f, indent=2)
    
    print("\n💾 Comparison report saved to: logs/model_comparison.json")

if __name__ == "__main__":
    compare_models()
