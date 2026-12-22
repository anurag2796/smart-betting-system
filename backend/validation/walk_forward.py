"""
Walk-Forward Validation for Betting Models

Implements realistic backtesting with:
- Time-series splits (no lookahead bias)
- Kelly Criterion bet sizing
- Bankroll tracking
- Performance metrics (ROI, Sharpe, Max Drawdown)
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import xgboost as xgb
from typing import Dict, List, Tuple
import logging

logger = logging.getLogger(__name__)


class WalkForwardValidator:
    """
    Simulates realistic betting with a trained model.
    
    Walks forward through time:
    1. Train on past data
    2. Predict on future data (out-of-sample)
    3. Size bets using Kelly Criterion
    4. Track bankroll and metrics
    """
    
    def __init__(self, initial_bankroll=1000.0, kelly_fraction=0.25, min_edge=0.03):
        self.initial_bankroll = initial_bankroll
        self.bankroll = initial_bankroll
        self.kelly_fraction = kelly_fraction
        self.min_edge = min_edge
        
        self.history = []
        self.bets_placed = 0
        self.bets_won = 0
        self.bets_lost = 0
    
    def calculate_kelly_stake(self, edge: float, odds: float) -> float:
        """Calculate exact Kelly stake from probability edge (p - 1/odds) and decimal odds."""
        if edge <= 0 or odds <= 1:
            return 0.0

        # f* = (p * odds - 1) / (odds - 1) = (edge * odds) / (odds - 1)
        optimal_fraction = (edge * odds) / (odds - 1.0)
        safe_fraction = optimal_fraction * self.kelly_fraction

        # Cap at 5% of bankroll
        safe_fraction = min(safe_fraction, 0.05)

        stake = self.bankroll * safe_fraction
        return max(stake, 0.0)


def chronological_splits(df: pd.DataFrame, date_col: str = "date", n_splits: int = 3, embargo_days: int = 2):
    """Yield strictly chronological (train_idx, test_idx) splits with an embargo gap."""
    ordered = df.sort_values(date_col)
    dates = pd.to_datetime(ordered[date_col])
    n = len(ordered)
    if n < (n_splits + 1):
        raise ValueError("not enough rows for chronological walk-forward splits")
    fold_size = n // (n_splits + 1)
    for k in range(1, n_splits + 1):
        train_end = k * fold_size
        cutoff_date = dates.iloc[train_end - 1]
        test_start_date = cutoff_date + pd.Timedelta(days=embargo_days)
        train_idx = ordered.index[:train_end].tolist()
        test_end = (k + 1) * fold_size if k < n_splits else n
        cand = ordered.iloc[train_end:test_end]
        test_idx = cand[pd.to_datetime(cand[date_col]) >= test_start_date].index.tolist()
        if train_idx and test_idx:
            yield train_idx, test_idx
    
    def simulate_bet(self, prob_predictions: np.ndarray, odds: np.ndarray, true_outcome: int):
        """
        Simulate a single bet.
        
        Args:
            prob_predictions: [p_H, p_D, p_A] model probabilities
            odds: [odds_H, odds_D, odds_A] decimal odds
            true_outcome: actual result (0=H, 1=D, 2=A)
        
        Returns:
            profit: amount won or lost
        """
        # Calculate edges for all outcomes
        implied_probs = 1.0 / odds
        edges = prob_predictions - implied_probs
        
        # Find best bet
        best_idx = np.argmax(edges)
        best_edge = edges[best_idx]
        
        # Only bet if edge > threshold
        if best_edge < self.min_edge:
            return 0.0, None
        
        # Calculate stake
        stake = self.calculate_kelly_stake(best_edge, odds[best_idx])
        
        if stake <= 0:
            return 0.0, None
        
        # Place bet and resolve
        won = (true_outcome == best_idx)
        
        if won:
            profit = stake * (odds[best_idx] - 1)
            self.bets_won += 1
        else:
            profit = -stake
            self.bets_lost += 1
        
        self.bankroll += profit
        self.bets_placed += 1
        
        self.history.append({
            'bankroll': self.bankroll,
            'profit': profit,
            'stake': stake,
            'edge': best_edge,
            'odds': odds[best_idx],
            'won': won,
            'selection': best_idx
        })
        
        return profit, best_idx
    
    def calculate_metrics(self) -> Dict:
        """Calculate performance metrics"""
        if not self.history:
            return {'error': 'No bets placed'}
        
        profits = [h['profit'] for h in self.history]
        
        # ROI
        total_invested = self.initial_bankroll
        roi = ((self.bankroll - self.initial_bankroll) / self.initial_bankroll) * 100
        
        # Win rate
        win_rate = (self.bets_won / self.bets_placed) * 100 if self.bets_placed > 0 else 0
        
        # Sharpe Ratio (annualized)
        if len(profits) > 1:
            returns = np.array(profits) / self.initial_bankroll
            sharpe = (np.mean(returns) / np.std(returns)) * np.sqrt(252) if np.std(returns) > 0 else 0
        else:
            sharpe = 0
        
        # Max Drawdown
        peak = self.initial_bankroll
        max_dd = 0
        for h in self.history:
            if h['bankroll'] > peak:
                peak = h['bankroll']
            dd = (peak - h['bankroll']) / peak
            max_dd = max(max_dd, dd)
        
        # Average edge
        avg_edge = np.mean([h['edge'] for h in self.history]) if self.history else 0
        
        return {
            'final_bankroll': self.bankroll,
            'profit': self.bankroll - self.initial_bankroll,
            'roi': roi,
            'total_bets': self.bets_placed,
            'wins': self.bets_won,
            'losses': self.bets_lost,
            'win_rate': win_rate,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_dd * 100,  # As percentage
            'avg_edge': avg_edge * 100,  # As percentage
        }


def run_backtest_comparison(X_train, y_train, odds_train, X_test, y_test, odds_test, 
                            initial_bankroll=1000.0):
    """
    Compare standard vs profit-weighted models on same test set.
    
    Returns:
        dict with results for both models
    """
    from ..ml_model import train_model, train_model_with_profit_loss
    
    print("="*70)
    print("BACKTEST COMPARISON: Standard vs Profit-Weighted")
    print("="*70)
    
    # Train both models
    print("\n1. Training STANDARD model (LogLoss)...")
    # Standard model expects (X, y, dates) but we don't have dates here
    # We'll use the low-level XGBoost API instead
    
    params_standard = {
        'objective': 'multi:softprob',
        'eval_metric': 'mlogloss',
        'max_depth': 4,
        'learning_rate': 0.1,
        'num_class': 3
    }
    
    dtrain_standard = xgb.DMatrix(X_train, label=y_train)
    model_standard = xgb.train(params_standard, dtrain_standard, num_boost_round=100, verbose_eval=False)
    
    print("✅ Standard model trained")
    
    print("\n2. Training PROFIT-WEIGHTED model...")
    
    # Create DMatrix with odds for profit-weighted
    dtrain_profit = xgb.DMatrix(X_train, label=y_train)
    from ..ml_model import profit_weighted_objective_factory
    custom_obj = profit_weighted_objective_factory(odds_train.values)
    # dtrain_profit.set_float_info('odds', odds_train.values.flatten())
    
    from ..ml_model import profit_weighted_objective_factory
    
    params_profit = {
        'max_depth': 4,
        'learning_rate': 0.05,
        'num_class': 3,
        'eval_metric': 'mlogloss'
    }
    
    model_profit = xgb.train(
        params_profit, 
        dtrain_profit, 
        num_boost_round=200,
        obj=custom_obj,
        verbose_eval=False
    )
    
    print("✅ Profit-weighted model trained")
    
    # Run backtests
    print("\n3. Running backtests...")
    
    # Standard model backtest
    validator_standard = WalkForwardValidator(initial_bankroll=initial_bankroll)
    dtest_standard = xgb.DMatrix(X_test)
    preds_standard = model_standard.predict(dtest_standard)
    
    for i in range(len(X_test)):
        validator_standard.simulate_bet(
            preds_standard[i],
            odds_test.iloc[i].values,
            y_test.iloc[i]
        )
    
    results_standard = validator_standard.calculate_metrics()
    
    # Profit-weighted model backtest
    validator_profit = WalkForwardValidator(initial_bankroll=initial_bankroll)
    dtest_profit = xgb.DMatrix(X_test)
    preds_profit = model_profit.predict(dtest_profit)
    
    for i in range(len(X_test)):
        validator_profit.simulate_bet(
            preds_profit[i],
            odds_test.iloc[i].values,
            y_test.iloc[i]
        )
    
    results_profit = validator_profit.calculate_metrics()
    
    # Print comparison
    print("\n" + "="*70)
    print("BACKTEST RESULTS")
    print("="*70)
    
    print(f"\n{'Metric':<25} {'Standard':>15} {'Profit-Weighted':>20} {'Improvement':>15}")
    print("-"*70)
    
    metrics = ['final_bankroll', 'profit', 'roi', 'total_bets', 'wins', 'losses', 
               'win_rate', 'sharpe_ratio', 'max_drawdown', 'avg_edge']
    
    for metric in metrics:
        val_std = results_standard.get(metric, 0)
        val_profit = results_profit.get(metric, 0)
        
        if metric in ['roi', 'win_rate', 'max_drawdown', 'avg_edge']:
            improvement = val_profit - val_std
            print(f"{metric:<25} {val_std:>14.2f}% {val_profit:>19.2f}% {improvement:>14.2f}%")
        elif metric == 'sharpe_ratio':
            improvement = val_profit - val_std
            print(f"{metric:<25} {val_std:>15.3f} {val_profit:>20.3f} {improvement:>15.3f}")
        elif metric in ['final_bankroll', 'profit']:
            improvement_pct = ((val_profit - val_std) / val_std * 100) if val_std != 0 else 0
            print(f"{metric:<25} ${val_std:>14.2f} ${val_profit:>19.2f} {improvement_pct:>14.1f}%")
        else:
            print(f"{metric:<25} {val_std:>15.0f} {val_profit:>20.0f}")
    
    print("="*70)
    
    # Determine winner
    if results_profit['roi'] > results_standard['roi']:
        improvement = results_profit['roi'] - results_standard['roi']
        print(f"\n🎉 PROFIT-WEIGHTED MODEL WINS! (+{improvement:.2f}% ROI improvement)")
    elif results_standard['roi'] > results_profit['roi']:
        difference = results_standard['roi'] - results_profit['roi']
        print(f"\n📊 Standard model performed better (+{difference:.2f}% ROI)")
    else:
        print(f"\n🤝 Models tied in performance")
    
    return {
        'standard': results_standard,
        'profit_weighted': results_profit,
        'standard_validator': validator_standard,
        'profit_validator': validator_profit
    }
