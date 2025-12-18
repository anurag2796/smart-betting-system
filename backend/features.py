import polars as pl
import numpy as np

def calculate_ema(df: pl.DataFrame, column: str, span: int = 5) -> pl.Series:
    """
    Calculates Exponential Moving Average for a column.
    Polars ewm_mean is efficient.
    """
    return df[column].ewm_mean(span=span, adjust=False)

def calculate_contextual_performance(
    goals_scored: float, 
    opponent_strength: float, 
    league_avg_goals: float = 1.35
) -> float:
    """
    Adjusts performance based on opponent strength.
    If you score 2 goals against a strong defense (strength < 1), your value goes UP.
    Formula: Raw / OpponentStrengthMultiplier
    """
    # Simplified logic: 
    # Opponent Strength: 1.0 = Average, 0.5 = Strong Defense, 1.5 = Weak Defense
    if opponent_strength == 0: return goals_scored
    
    adjusted = goals_scored / opponent_strength
    return adjusted

def detect_steam_move(
    current_odds: float,
    previous_odds: float,
    threshold: float = 0.1
) -> bool:
    """
    Detects if odds dropped significantly (Steam Move).
    e.g. 2.0 -> 1.8 (drop of 0.2)
    """
    drop = previous_odds - current_odds
    return drop >= threshold
