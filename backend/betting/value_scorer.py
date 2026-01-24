"""
Multi-factor bet selection using value scoring.

Instead of simple edge threshold, evaluates bets on multiple dimensions:
- Statistical edge
- Prediction confidence
- Team form consistency  
- Historical matchup advantage
- Odds value

Replaces: "if edge > 2% and confidence > 55%" 
With: "if value_score > threshold and passes quality filters"
"""

import numpy as np
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class ValueScorer:
    """Intelligent bet selection using multi-factor scoring."""
    
    def __init__(self, 
                 edge_weight: float = 0.35,
                 confidence_weight: float = 0.25,
                 consistency_weight: float = 0.20,
                 h2h_weight: float = 0.10,
                 odds_value_weight: float = 0.10):
        """
        Initialize value scorer with weights.
        
        Weights should sum to 1.0 for interpretability.
        """
        self.edge_weight = edge_weight
        self.confidence_weight = confidence_weight
        self.consistency_weight = consistency_weight
        self.h2h_weight = h2h_weight
        self.odds_value_weight = odds_value_weight
        
        # Validate weights
        total = sum([edge_weight, confidence_weight, consistency_weight, 
                    h2h_weight, odds_value_weight])
        if abs(total - 1.0) > 0.01:
            logger.warning(f"Weights sum to {total}, not 1.0. Normalizing...")
            norm = 1.0 / total
            self.edge_weight *= norm
            self.confidence_weight *= norm
            self.consistency_weight *= norm
            self.h2h_weight *= norm
            self.odds_value_weight *= norm
    
    def calculate_edge_score(self, model_prob: float, market_prob: float) -> float:
        """
        Score based on statistical edge.
        
        Edge = model_prob - market_prob
        Normalized to 0-1 where:
        - 0.0 = no edge or negative edge
        - 0.5 = 10% edge (good)
        - 1.0 = 20%+ edge (excellent, rare)
        """
        edge = model_prob - market_prob
        
        if edge <= 0:
            return 0.0
        
        # Normalize: 20% edge = 1.0, linear scaling
        normalized = min(edge / 0.20, 1.0)
        return normalized
    
    def calculate_confidence_score(self, top_prob: float, second_prob: float) -> float:
        """
        Score based on prediction confidence.
        
        Measures gap between top prediction and second-best.
        Higher gap = more confident prediction.
        
        Returns 0-1 where:
        - 0.0 = very uncertain (probabilities close)
        - 0.5 = moderate confidence
        - 1.0 = very confident (large gap)
        """
        gap = top_prob - second_prob
        
        # Normalize: 30% gap = 1.0 (rare), linear scaling
        normalized = min(gap / 0.30, 1.0)
        return normalized
    
    def calculate_consistency_score(self, recent_points: int, 
                                    streak_length: int) -> float:
        """
        Score based on team form consistency.
        
        Prefers teams with stable recent performance (long streaks) or high points.
        
        Args:
            recent_points: Points in last 5 games (0-15)
            streak_length: Current streak length (win/loss/draw)
            
        Returns 0-1 where high score = consistent strong form
        """
        # Points contribution (0-1, where 12/15 = 0.8)
        points_score = recent_points / 15.0
        
        # Streak contribution (long streaks imply consistency)
        # Normalize streak: 5+ games = 1.0
        streak_bonus = min(streak_length / 5.0, 1.0)
        
        # Combine (60% points, 40% streak)
        return 0.6 * points_score + 0.4 * streak_bonus
    
    def calculate_h2h_score(self, h2h_record: Dict) -> float:
        """
        Score based on head-to-head history.
        
        Args:
            h2h_record: Dict with 'wins', 'draws', 'losses', 'total'
            
        Returns 0-1 where:
        - 0.0 = poor H2H record
        - 0.5 = neutral (50% win rate)
        - 1.0 = dominant H2H record
        """
        total = h2h_record.get('total', 0)
        
        if total == 0:
            return 0.5  # Neutral if no history
        
        wins = h2h_record.get('wins', 0)
        draws = h2h_record.get('draws', 0)
        
        # Points-based: 3 for win, 1 for draw
        points = wins * 3 + draws
        max_points = total * 3
        
        return points / max_points if max_points > 0 else 0.5
    
    def calculate_odds_value_score(self, odds: float) -> float:
        """
        Score based on odds favorability.
        
        Prefer odds in "value zone" (1.8-3.5) vs extreme odds.
        
        Returns 0-1 where:
        - 0.0 = extreme odds (too short or too long)
        - 1.0 = optimal value odds (2.0-2.5 range)
        """
        if odds < 1.5:
            # Too short - minimal value
            return 0.2
        elif odds <= 2.5:
            # Optimal zone
            return 1.0
        elif odds <= 3.5:
            # Good zone
            return 0.8
        elif odds <= 5.0:
            # Acceptable
            return 0.5
        else:
            # Too long - risky
            return 0.3
    
    def calculate_value_score(self,
                             model_prob: float,
                             market_prob: float,
                             probabilities: np.ndarray,
                             recent_points: int,
                             streak_length: int,
                             h2h_record: Dict,
                             odds: float) -> Dict:
        """
        Calculate overall value score for a bet.
        
        Returns dict with:
        - overall_score: 0-1 composite score
        - component_scores: breakdown by factor
        - recommendation: 'strong_bet', 'bet', 'skip'
        """
        # Calculate component scores
        edge_score = self.calculate_edge_score(model_prob, market_prob)
        
        # Get confidence from probability distribution
        sorted_probs = np.sort(probabilities)[::-1]
        confidence_score = self.calculate_confidence_score(
            sorted_probs[0], sorted_probs[1]
        )
        
        consistency_score = self.calculate_consistency_score(
            recent_points, streak_length
        )
        
        h2h_score = self.calculate_h2h_score(h2h_record)
        
        odds_value_score = self.calculate_odds_value_score(odds)
        
        # Weighted combination
        overall_score = (
            self.edge_weight * edge_score +
            self.confidence_weight * confidence_score +
            self.consistency_weight * consistency_score +
            self.h2h_weight * h2h_score +
            self.odds_value_weight * odds_value_score
        )
        
        # Determine recommendation
        if overall_score >= 0.65:
            recommendation = 'strong_bet'
        elif overall_score >= 0.45:
            recommendation = 'bet'
        else:
            recommendation = 'skip'
        
        return {
            'overall_score': overall_score,
            'recommendation': recommendation,
            'components': {
                'edge': edge_score,
                'confidence': confidence_score,
                'consistency': consistency_score,
                'h2h': h2h_score,
                'odds_value': odds_value_score
            }
        }
    
    def should_place_bet(self, value_score: float, 
                         min_threshold: float = 0.45) -> bool:
        """
        Decide if bet should be placed based on value score.
        
        Args:
            value_score: Overall value score (0-1)
            min_threshold: Minimum score to bet (default 0.45)
            
        Returns:
            True if bet meets threshold
        """
        return value_score >= min_threshold


# Example usage
if __name__ == "__main__":
    scorer = ValueScorer()
    
    # Test scenario: Liverpool vs Man United
    result = scorer.calculate_value_score(
        model_prob=0.55,      # Model thinks Liverpool 55%
        market_prob=0.48,     # Market implies 48% (odds ~2.08)
        probabilities=np.array([0.55, 0.25, 0.20]),  # [home, draw, away]
        recent_points=12,     # Liverpool: 4W, 0D, 1L
        streak_length=4,      # 4 game winning streak
        h2h_record={'wins': 6, 'draws': 2, 'losses': 2, 'total': 10},
        odds=2.08
    )
    
    print("Value Scoring Example:")
    print("="*50)
    print(f"Overall Score: {result['overall_score']:.3f}")
    print(f"Recommendation: {result['recommendation']}")
    print("\nComponent Breakdown:")
    for component, score in result['components'].items():
        print(f"  {component:12s}: {score:.3f}")
    print("="*50)
    
    should_bet = scorer.should_place_bet(result['overall_score'])
    print(f"\nPlace bet? {should_bet}")
