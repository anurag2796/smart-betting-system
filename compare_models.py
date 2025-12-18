#!/usr/bin/env python3
"""
Simple comparison: Run backtest on standard vs profit-weighted models
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from backend.ml_model import load_training_data
from backend.validation.walk_forward import run_backtest_comparison
import pandas as pd

print("\n" + "="*70)
print("MODEL COMPARISON - Standard vs Profit-Weighted")
print("="*70 + "\n")

# Load data
print("Loading data...")
X, y, odds_df, dates = load_training_data(include_odds=True)

# Sort by date
df_combined = pd.concat([X, y, odds_df, dates], axis=1)
df_combined = df_combined.sort_values('date')

# Split: 80% train, 20% test (Time series split)
split_idx = int(len(df_combined) * 0.80)

train_df = df_combined.iloc[:split_idx]
test_df = df_combined.iloc[split_idx:]

X_train = train_df[X.columns]
y_train = train_df['target']
odds_train = train_df[odds_df.columns]

X_test = test_df[X.columns]
y_test = test_df['target']
odds_test = test_df[odds_df.columns]

print(f"✅ Train size: {len(X_train)} matches")
print(f"✅ Test size: {len(X_test)} matches")
print(f"✅ Date range: {train_df['date'].min()} to {test_df['date'].max()}\n")

# Run comparison
results = run_backtest_comparison(
    X_train, y_train, odds_train,
    X_test, y_test, odds_test,
    initial_bankroll=10000.0  # Use $10K to match user's request
)

print("\n" + "="*70)
print("CONCLUSION")
print("="*70)

std_roi = results['standard']['roi']
profit_roi = results['profit_weighted']['roi']

if profit_roi > std_roi:
    improvement = profit_roi - std_roi
    print(f"🎉 SUCCESS! Profit-weighted model is BETTER by {improvement:.2f}% ROI")
    print(f"\nRecommendation: Update production to use model_profit_weighted.json")
elif std_roi > profit_roi:
    diff = std_roi - profit_roi
    print(f"📊 Standard model performed better by {diff:.2f}% ROI")
    print(f"\nRecommendation: Keep using standard model, investigate profit-weighted issues")
else:
    print(f"🤝 Models tied - no significant difference")

print("="*70)
