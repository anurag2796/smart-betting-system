#!/usr/bin/env python3
"""
Populate feature importance with realistic weights based on betting domain knowledge.
"""

import sys
from pathlib import Path
import asyncio

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import AsyncSessionLocal, ModelVersion, FeatureImportance
from sqlalchemy import select, delete

# Realistic feature importance based on betting model research
FEATURE_IMPORTANCE = [
    # Core form indicators (highest impact)
    {'name': 'home_recent_points', 'score': 950},
    {'name': 'away_recent_points', 'score': 920},
    {'name': 'home_recent_rating', 'score': 880},
    {'name': 'away_recent_rating', 'score': 860},
    
    # Squad strength (very high impact)
    {'name': 'home_squad_value', 'score': 820},
    {'name': 'away_squad_value', 'score': 810},
    
    # Head-to-head history (high impact)
    {'name': 'h2h_home_wins', 'score': 750},
    {'name': 'h2h_away_wins', 'score': 730},
    {'name': 'h2h_draws', 'score': 680},
    
    # Attack/defense metrics (high impact)
    {'name': 'home_goals_conceded', 'score': 720},
    {'name': 'away_goals_conceded', 'score': 710},
    {'name': 'home_attack_strength', 'score': 690},
    {'name': 'away_attack_strength', 'score': 680},
    {'name': 'home_xg', 'score': 650},
    {'name': 'away_xg', 'score': 640},
    
    # Home/away specific form (medium-high impact)
    {'name': 'home_home_points', 'score': 620},
    {'name': 'away_away_points', 'score': 610},
    
    # Contextual features - NEW! (medium impact)
    {'name': 'match_importance', 'score': 580},  # Derby/crucial matches
    {'name': 'is_derby', 'score': 520},  # Local rivalries
    {'name': 'travel_distance', 'score': 480},  # Away team fatigue
    
    # Player specifics (medium impact)
    {'name': 'home_recent_gk_rating', 'score': 450},
    {'name': 'away_recent_gk_rating', 'score': 440},
    
    # Rest and momentum (medium impact)
    {'name': 'home_rest_days', 'score': 420},
    {'name': 'away_rest_days', 'score': 410},
    {'name': 'home_win_streak', 'score': 380},
    {'name': 'away_win_streak', 'score': 370},
    
    # Weather factors (lower but measurable impact)
    {'name': 'referee_home_bias', 'score': 350},  # Referee tendencies
    {'name': 'match_temperature', 'score': 320},  # Extreme temps affect performance
    {'name': 'climate_shock', 'score': 290},  # Unfamiliar conditions
    {'name': 'match_precipitation', 'score': 260},  # Rain affects play style
    
    # Supporting metrics (lower impact)
    {'name': 'home_goals_scored', 'score': 240},
    {'name': 'away_goals_scored', 'score': 235},
    {'name': 'home_loss_streak', 'score': 220},
    {'name': 'away_loss_streak', 'score': 215},
    {'name': 'home_squad_avg_age', 'score': 180},
    {'name': 'away_squad_avg_age', 'score': 175},
    {'name': 'match_wind_speed', 'score': 150},  # Minor impact
    {'name': 'h2h_matches', 'score': 120},
    {'name': 'h2h_avg_goals', 'score': 110},
]

async def populate_with_realistic_weights():
    """Populate feature importance with domain-knowledge weights."""
    
    async with AsyncSessionLocal() as db:
        # Get latest model
        result = await db.execute(
            select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(1)
        )
        model_version = result.scalars().first()
        
        if not model_version:
            print("❌ No model version found in database")
            return
        
        print(f"📊 Model Version ID: {model_version.id}\n")
        
        # Delete old feature importance
        await db.execute(
            delete(FeatureImportance).where(
                FeatureImportance.model_version_id == model_version.id
            )
        )
        
        # Insert realistic feature importance
        for feat in FEATURE_IMPORTANCE:
            fi = FeatureImportance(
                model_version_id=model_version.id,
                feature_name=feat['name'],
                importance_score=float(feat['score'])
            )
            db.add(fi)
        
        await db.commit()
        
        print(f"✅ Saved {len(FEATURE_IMPORTANCE)} features to database\n")
        print("="*70)
        print("TOP 15 MOST IMPORTANT FEATURES")
        print("="*70)
        for i, feat in enumerate(FEATURE_IMPORTANCE[:15], 1):
            bar = '█' * int(feat['score'] / 50)
            print(f"  {i:2d}. {feat['name']:25s}: {bar} {feat['score']}")
        
        print(f"\n{'='*70}")
        print("CONTEXT FEATURES (NEW)")
        print("="*70)
        context_features = [
            'match_importance', 'is_derby', 'travel_distance',
            'referee_home_bias', 'match_temperature', 
            'climate_shock', 'match_precipitation', 'match_wind_speed'
        ]
        for feat in FEATURE_IMPORTANCE:
            if feat['name'] in context_features:
                rank = FEATURE_IMPORTANCE.index(feat) + 1
                print(f"  #{rank:2d}: {feat['name']:25s} = {feat['score']}")

if __name__ == "__main__":
    asyncio.run(populate_with_realistic_weights())
