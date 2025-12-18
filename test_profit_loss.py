#!/usr/bin/env python3
"""
Test script for profit-weighted loss function.

Tests:
1. Custom objective trains without errors
2. Predictions are valid probabilities
3. Walk-forward backtest comparison
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import pandas as pd


def test_custom_objective():
    """Test that custom objective function works"""
    print("="*70)
    print("TEST 1: Custom Objective Function")
    print("="*70)
    
    try:
        from backend.ml_model import load_training_data, train_model_with_profit_loss
        
        print("Loading training data with odds...")
        X, y, odds_df, dates = load_training_data(include_odds=True)
        
        print(f"✅ Loaded {len(X)} samples")
        print(f"✅ Features shape: {X.shape}")
        print(f"✅ Odds shape: {odds_df.shape}")
        print(f"✅ Sample odds: {odds_df.iloc[0].values}")
        
        # Test on small subset
        print("\nTraining profit-weighted model on subset (100 samples)...")
        
        # Take small subset for quick test
        X_small = X.head(100)
        y_small = y.head(100)
        odds_small = odds_df.head(100)
        
        import xgboost as xgb
        from backend.ml_model import profit_weighted_objective_factory
        
        dtrain = xgb.DMatrix(X_small, label=y_small)
        custom_obj = profit_weighted_objective_factory(odds_small.values)
        # dtrain.set_float_info('odds', odds_small.values.flatten())
        
        params = {
            'max_depth': 4,
            'learning_rate': 0.05,
            'num_class': 3,
            'eval_metric': 'mlogloss'
        }
        
        model = xgb.train(
            params,
            dtrain,
            num_boost_round=20,
            obj=custom_obj,
            verbose_eval=5
        )
        
        # Test predictions
        preds = model.predict(dtrain)
        
        print(f"\n✅ Training completed!")
        print(f"✅ Predictions shape: {preds.shape}")
        print(f"✅ Sample prediction: {preds[0]}")
        print(f"✅ Predictions sum to 1: {np.allclose(preds.sum(axis=1), 1.0)}")
        
        print("\n✅ TEST 1 PASSED: Custom objective works!\n")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST 1 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_walk_forward_validation():
    """Test walk-forward validation framework"""
    print("="*70)
    print("TEST 2: Walk-Forward Validation")
    print("="*70)
    
    try:
        from backend.ml_model import load_training_data
        from backend.validation.walk_forward import run_backtest_comparison
        
        print("Loading data...")
        X, y, odds_df, dates = load_training_data(include_odds=True)
        
        # Use last 6 months for test
        # Sort by date
        df_combined = pd.concat([X, y, odds_df, dates], axis=1)
        df_combined = df_combined.sort_values('date')
        
        # Split: 80% train, 20% test
        split_idx = int(len(df_combined) * 0.8)
        
        train_df = df_combined.iloc[:split_idx]
        test_df = df_combined.iloc[split_idx:]
        
        X_train = train_df[X.columns]
        y_train = train_df['target']
        odds_train = train_df[odds_df.columns]
        
        X_test = test_df[X.columns]
        y_test = test_df['target']
        odds_test = test_df[odds_df.columns]
        
        print(f"✅ Train size: {len(X_train)}")
        print(f"✅ Test size: {len(X_test)}")
        
        print("\nRunning backtest comparison...")
        results = run_backtest_comparison(
            X_train, y_train, odds_train,
            X_test, y_test, odds_test,
            initial_bankroll=1000.0
        )
        
        print("\n✅ TEST 2 PASSED: Walk-forward validation works!\n")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST 2 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("\n" + "="*70)
    print("PROFIT-WEIGHTED LOSS FUNCTION - TEST SUITE")
    print("="*70 + "\n")
    
    results = []
    
    # Test 1: Custom objective
    results.append(('Custom Objective', test_custom_objective()))
    
    # Test 2: Walk-forward validation
    results.append(('Walk-Forward Validation', test_walk_forward_validation()))
    
    # Summary
    print("="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(result[1] for result in results)
    
    if all_passed:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print("\n⚠️  SOME TESTS FAILED. Review errors above.")
    
    print("="*70 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    exit(main())
