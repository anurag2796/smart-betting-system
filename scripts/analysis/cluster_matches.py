#!/usr/bin/env python3
"""
Match Clustering Analysis Script
Uses K-Means clustering to group matches into distinct styles/categories.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

# Set environment variable to force sklearn to use physical cores to avoid OpenMP error
os.environ["LOKY_MAX_CPU_COUNT"] = str(os.cpu_count())

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.decomposition import PCA
from backend.ml_model import load_training_data
import matplotlib.pyplot as plt

def cluster_matches(n_clusters=5):
    print("="*70)
    print("🧠 MATCH CLUSTERING ANALYSIS")
    print("="*70)
    
    # 1. Load Data
    print("Loading match data...")
    # We don't need odds for clustering features, but we need them for ROI analysis
    # We don't need odds for clustering features, but we need them for ROI analysis
    # Try fetching WITH odds first, if empty, fetch WITHOUT odds
    try:
        X, y, odds_df, dates = load_training_data(include_odds=True)
        print(f"DEBUG: Loaded {len(X)} matches with odds.")
    except Exception as e:
        print("DEBUG: Failed to load with odds or empty, trying without...")
        X, y, dates = load_training_data(include_odds=False)
        # Mock odds for ROI calc if missing
        odds_df = pd.DataFrame({'home_odds': [2.5]*len(X), 'draw_odds': [3.0]*len(X), 'away_odds': [2.8]*len(X)})
        print(f"DEBUG: Loaded {len(X)} matches without odds (Mocking odds for ROI).")
    
    # Combine into one DF for analysis
    df = X.copy()
    df['target'] = y # 0=H, 1=D, 2=A
    df['date'] = dates
    df['home_odds'] = odds_df['home_odds']
    df['draw_odds'] = odds_df['draw_odds']
    df['away_odds'] = odds_df['away_odds']
    
    print(f"Loaded {len(df)} matches.")
    
    # 2. Select Features for Clustering
    # We want "Style" features, not just "Quality" features (though quality is part of style).
    # Good candidates: xG, Goals Scored/Conceded (Offensive vs Defensive), Squad Value (Elite vs Lower)
    
    cluster_features = [
        'home_attack_strength', 'away_attack_strength',
        'home_goals_scored', 'away_goals_scored', # Attack
        'home_goals_conceded', 'away_goals_conceded', # Defense
        'home_xg', 'away_xg', # Underlying performance
        'home_squad_value', 'away_squad_value', # Team Tier
        'home_recent_momentum', 'away_recent_momentum' # Form
    ]
    
    # Check if features exist (some older DBs might miss new features)
    final_features = [f for f in cluster_features if f in df.columns]
    
    if not final_features:
        print("Error: No valid clustering features found!")
        return
        
    print(f"Clustering based on {len(final_features)} features: {final_features}")
    
    # 3. Preprocess
    X_cluster = df[final_features].fillna(0)
    
    # Scale data (StandardScaler is crucial for K-Means)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_cluster)
    
    # 4. Clustering (K-Means)
    print(f"Running K-Means (K={n_clusters})...")
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    df['cluster'] = kmeans.fit_predict(X_scaled)
    
    # 5. Analysis per Cluster
    print("\n" + "="*70)
    print("📊 CLUSTER ANALYSIS REPORT")
    print("="*70)
    
    # Calculate Cluster Stats
    for k in range(n_clusters):
        cluster_data = df[df['cluster'] == k]
        size = len(cluster_data)
        pct = (size / len(df)) * 100
        
        # Calculate ROI if we bet blindly on Home Fav
        # Strategy: Flat bet on Home if Home Odds < 2.0 (Fav)
        # Just a heuristic to see "Predictability"
        
        print(f"\n🔹 CLUSTER {k} ({size} matches, {pct:.1f}%)")
        print("-" * 40)
        
        # Characteristic Features (Mean values relative to global mean)
        # If mean > 0.5 std dev above global => HIGH
        # If mean < -0.5 std dev below global => LOW
        
        global_mean = X_cluster.mean()
        cluster_mean = cluster_data[final_features].mean()
        
        descriptors = []
        for feat in final_features:
            val = cluster_mean[feat]
            glob = global_mean[feat]
            
            # Simple heuristic
            if feat == 'home_squad_value':
                if val > 500: descriptors.append("Elite Home Team")
                elif val < 100: descriptors.append("Small Home Team")
            elif 'goals_scored' in feat:
                 if val > 1.8: descriptors.append(f"High {feat.split('_')[0].title()} Scoring")
            
        # Top defining traits (using centroid differences)
        diff = (cluster_mean - global_mean) / global_mean.replace(0, 1) # % diff
        top_diffs = diff.abs().sort_values(ascending=False).head(4)
        
        print("Key Traits:")
        for feat, d in top_diffs.items():
            direction = "HIGHER" if cluster_mean[feat] > global_mean[feat] else "LOWER"
            print(f"  - {feat}: {direction} ({cluster_mean[feat]:.2f} vs avg {global_mean[feat]:.2f})")
            
        # Betting Stats
        # Win Rates
        home_wins = (cluster_data['target'] == 0).sum()
        draws = (cluster_data['target'] == 1).sum()
        away_wins = (cluster_data['target'] == 2).sum()
        
        print(f"Outcomes: H: {(home_wins/size)*100:.1f}% | D: {(draws/size)*100:.1f}% | A: {(away_wins/size)*100:.1f}%")
        
        # Volatility Check (e.g., avg odds of winner)
        # Higher avg odds of winner = more upsets
        # We need to find the odds of the WINNING selection
        
        # Vectorized calculation of winning odds
        # 0 -> home_odds, 1 -> draw_odds, 2 -> away_odds
        winning_odds = []
        rows = cluster_data[['target', 'home_odds', 'draw_odds', 'away_odds']].values
        for r in rows:
            target = int(r[0])
            # target 0 is index 1 (home), 1 is index 2, 2 is index 3
            w_odd = r[target+1]
            winning_odds.append(w_odd)
            
        avg_winner_price = np.mean(winning_odds)
        print(f"Avg Winner Odds: {avg_winner_price:.2f} (Higher = More Upsets)")
        
        # Suggestion
        suggestion = "Balanced"
        if avg_winner_price > 3.0: suggestion = "High Volatility (Avoid or Bet Underdogs)"
        elif avg_winner_price < 1.8: suggestion = "Predictable (Back Favorites)"
        
        print(f"Suggestion: {suggestion}")

    print("\nScript Complete.")

if __name__ == "__main__":
    cluster_matches()
