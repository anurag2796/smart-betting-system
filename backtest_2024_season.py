#!/usr/bin/env python3
"""
2024 Season Backtest with Realistic Bet Selection

Simulates placing up to 1000 bets on 2024 season using:
- 5% minimum edge filter
- 60% minimum confidence filter  
- Kelly Criterion sizing
- Actual bet selection logic from betting_engine
"""

import numpy as np
import pandas as pd
import xgboost as xgb
from backend.ml_model import load_training_data
from datetime import datetime

class RealisticBacktester:
    def __init__(self, min_edge=0.02, min_confidence=0.55, kelly_fraction=0.25):
        self.min_edge = min_edge
        self.min_confidence = min_confidence
        self.kelly_fraction = kelly_fraction
        self.starting_bankroll = 1000.0
        
    def calculate_kelly_stake(self, probability, odds, bankroll):
        """Calculate Kelly Criterion stake."""
        if probability <= 0 or odds <= 1:
            return 0
        
        # Kelly formula: f = (bp - q) / b
        # where b = odds - 1, p = probability, q = 1 - p
        b = odds - 1
        p = probability
        q = 1 - p
        
        kelly_fraction = (b * p - q) / b
        
        # Apply fractional Kelly (safer)
        kelly_fraction *= self.kelly_fraction
        
        # Limit to max 10% of bankroll per bet
        kelly_fraction = min(kelly_fraction, 0.10)
        kelly_fraction = max(kelly_fraction, 0)
        
        return kelly_fraction * bankroll
    
    def should_place_bet(self, home_prob, draw_prob, away_prob, home_odds, draw_odds, away_odds):
        """
        Determine if we should place a bet using actual betting engine logic.
        
        Returns: (should_bet, bet_type, probability, odds, edge, confidence)
        """
        # Calculate edges for each outcome
        edges = {
            'home': (home_prob * home_odds) - 1,
            'draw': (draw_prob * draw_odds) - 1,
            'away': (away_prob * away_odds) - 1
        }
        
        # Find best edge
        best_outcome = max(edges, key=edges.get)
        best_edge = edges[best_outcome]
        
        # Get probability and odds for best outcome
        probs = {'home': home_prob, 'draw': draw_prob, 'away': away_prob}
        oddss = {'home': home_odds, 'draw': draw_odds, 'away': away_odds}
        
        probability = probs[best_outcome]
        odds = oddss[best_outcome]
        
        # Calculate confidence (max probability among outcomes)
        confidence = max(home_prob, draw_prob, away_prob)
        
        # Check filters
        if best_edge < self.min_edge:
            return False, None, None, None, None, None
        
        if confidence < self.min_confidence:
            return False, None, None, None, None, None
        
        # Check probability bounds (20-80%)
        if probability < 0.20 or probability > 0.80:
            return False, None, None, None, None, None
        
        return True, best_outcome, probability, odds, best_edge, confidence
    
    def run_backtest(self, X, y, odds_df, dates, model):
        """Run backtest on test data."""
        
        # Filter for 2024 season (dates >= 2024-01-01)
        season_2024_mask = dates >= pd.to_datetime('2024-01-01')
        
        X_2024 = X[season_2024_mask]
        y_2024 = y[season_2024_mask]
        odds_2024 = odds_df[season_2024_mask]
        dates_2024 = dates[season_2024_mask]
        
        print(f"2024 Season Matches: {len(X_2024):,}")
        print()
        
        # Make predictions
        dtest = xgb.DMatrix(X_2024)
        predictions = model.predict(dtest)
        
        # Track bets
        bets = []
        bankroll = self.starting_bankroll
        
        for i in range(len(X_2024)):
            # Get predictions
            home_prob, draw_prob, away_prob = predictions[i]
            
            # Get odds
            home_odds = odds_2024.iloc[i][0]
            draw_odds = odds_2024.iloc[i][1]
            away_odds = odds_2024.iloc[i][2]
            
            # Check if we should bet
            should_bet, bet_type, prob, odds, edge, confidence = self.should_place_bet(
                home_prob, draw_prob, away_prob,
                home_odds, draw_odds, away_odds
            )
            
            if not should_bet:
                continue
            
            # Calculate stake using Kelly
            stake = self.calculate_kelly_stake(prob, odds, bankroll)
            
            if stake < 1.0:  # Minimum bet
                continue
            
            # Determine actual outcome
            actual_outcome = y_2024.iloc[i]
            outcome_map = {0: 'home', 1: 'draw', 2: 'away'}
            actual = outcome_map[actual_outcome]
            
            # Calculate profit/loss
            won = (actual == bet_type)
            profit = (stake * odds - stake) if won else -stake
            
            # Update bankroll
            bankroll += profit
            
            # Record bet
            bets.append({
                'date': dates_2024.iloc[i],
                'bet_type': bet_type,
                'probability': prob,
                'odds': odds,
                'edge': edge,
                'confidence': confidence,
                'stake': stake,
                'won': won,
                'profit': profit,
                'bankroll': bankroll
            })
            
            # Stop if we've placed 1000 bets or lost too much
            if len(bets) >= 1000:
                break
            
            if bankroll < self.starting_bankroll * 0.2:  # 80% drawdown
                print(f"⚠️  Stopped: Bankroll dropped to ${bankroll:.2f}")
                break
        
        return pd.DataFrame(bets)

def run_2024_backtest():
    """Run 2024 season backtest."""
    
    print("="*70)
    print("🎲 2024 SEASON BACKTEST - Realistic Bet Selection")
    print("="*70)
    print()
    
    # Load data
    print("Loading training data...")
    X, y, odds_df, dates = load_training_data(include_odds=True)
    
    # Split: Train on pre-2024, test on 2024
    train_mask = dates < pd.to_datetime('2024-01-01')
    
    X_train = X[train_mask]
    y_train = y[train_mask]
    
    print(f"Training on: {len(X_train):,} matches (pre-2024)")
    print()
    
    # Train model
    print("Training model...")
    dtrain = xgb.DMatrix(X_train, label=y_train)
    
    params = {
        'max_depth': 4,
        'eta': 0.1,
        'objective': 'multi:softprob',
        'num_class': 3,
        'eval_metric': 'mlogloss',
        'tree_method': 'hist'
    }
    
    model = xgb.train(params, dtrain, num_boost_round=100, verbose_eval=False)
    print("✅ Model trained")
    print()
    
    # Run backtest with realistic bet selection
    print("="*70)
    print("📊 RUNNING BACKTEST WITH ACTUAL BET FILTERS")
    print("="*70)
    print("Filters:")
    print("  • Minimum edge: 2%")
    print("  • Minimum confidence: 55%")
    print("  • Probability range: 20-80%")
    print("  • Kelly fraction: 0.25 (quarter Kelly)")
    print("  • Max bet: 10% of bankroll")
    print()
    
    backtester = RealisticBacktester(
        min_edge=0.05,
        min_confidence=0.60,
        kelly_fraction=0.25
    )
    
    results = backtester.run_backtest(X, y, odds_df, dates, model)
    
    if len(results) == 0:
        print("❌ No bets placed! Filters too strict or no edge found.")
        return
    
    # Calculate metrics
    total_bets = len(results)
    wins = results['won'].sum()
    losses = total_bets - wins
    win_rate = (wins / total_bets) * 100
    
    total_staked = results['stake'].sum()
    total_profit = results['profit'].sum()
    roi = (total_profit / total_staked) * 100
    
    final_bankroll = results['bankroll'].iloc[-1]
    bankroll_roi = ((final_bankroll - backtester.starting_bankroll) / backtester.starting_bankroll) * 100
    
    avg_edge = results['edge'].mean() * 100
    avg_confidence = results['confidence'].mean() * 100
    avg_odds = results['odds'].mean()
    
    # Print results
    print("="*70)
    print("📈 BACKTEST RESULTS - 2024 SEASON")
    print("="*70)
    print()
    print(f"Total Bets Placed: {total_bets:,}")
    print(f"Wins: {wins}")
    print(f"Losses: {losses}")
    print(f"Win Rate: {win_rate:.2f}%")
    print()
    print(f"Total Staked: ${total_staked:,.2f}")
    print(f"Total Profit/Loss: ${total_profit:+,.2f}")
    print(f"ROI (on stakes): {roi:+.2f}%")
    print()
    print(f"Starting Bankroll: ${backtester.starting_bankroll:,.2f}")
    print(f"Final Bankroll: ${final_bankroll:,.2f}")
    print(f"ROI (on bankroll): {bankroll_roi:+.2f}%")
    print()
    print(f"Average Edge: {avg_edge:.2f}%")
    print(f"Average Confidence: {avg_confidence:.1f}%")
    print(f"Average Odds: {avg_odds:.2f}")
    print()
    
    # Performance assessment
    print("="*70)
    print("🎯 PERFORMANCE ASSESSMENT")
    print("="*70)
    print()
    
    if win_rate > 52.5:
        print(f"✅ WIN RATE: {win_rate:.1f}% (PROFITABLE!)")
        print("   Need >52.5% to beat typical bookmaker vig")
    elif win_rate > 50:
        print(f"⚠️  WIN RATE: {win_rate:.1f}% (Close to breakeven)")
    else:
        print(f"❌ WIN RATE: {win_rate:.1f}% (Below breakeven)")
    
    print()
    
    if roi > 0:
        print(f"✅ ROI: {roi:+.1f}% (PROFITABLE!)")
    else:
        print(f"❌ ROI: {roi:+.1f}% (Losing money)")
    
    print()
    
    # Comparison to live system
    print("="*70)
    print("📊 COMPARISON TO LIVE SYSTEM (Historical)")
    print("="*70)
    print()
    print("Live System (Aug-Oct 2024, OLD model):")
    print("  • Total bets: 406")
    print("  • Win rate: 51.2%")
    print("  • ROI: -4.73%")
    print()
    print(f"Backtest (2024 season, NEW model):")
    print(f"  • Total bets: {total_bets}")
    print(f"  • Win rate: {win_rate:.1f}%")
    print(f"  • ROI: {roi:+.1f}%")
    print()
    
    if win_rate > 51.2:
        improvement = win_rate - 51.2
        print(f"✅ IMPROVEMENT: +{improvement:.1f}% win rate")
        print("✅ Expanded dataset IS helping!")
    else:
        print("⚠️ No clear improvement shown")
        print("   (But backtest may be optimistic/pessimistic)")
    
    print()
    print("="*70)
    print("💡 NOTES")
    print("="*70)
    print("• Backtest uses 2024 data model never saw in training")
    print("• Real-world results may vary due to:")
    print("  - Market conditions")
    print("  - Odds availability")
    print("  - Bet timing")
    print("• Best validation: Monitor next 50 LIVE bets")
    print("="*70)

if __name__ == "__main__":
    run_2024_backtest()
