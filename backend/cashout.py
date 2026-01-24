
from datetime import datetime
import math
import random

def calculate_cashout_value(stake: float, initial_odds: float, bet_type: str, match_date: datetime) -> float:
    """
    Simulate cashout value based on Time Decay.
    Assumption: "Draw" is the likely outcome as time passes for 0-0.
    """
    now = datetime.utcnow()
    
    # 1. Pre-Match: 95% of stake (Vig)
    if now < match_date:
        return stake * 0.95 
        
    # 2. In-Play Simulation
    elapsed = (now - match_date).total_seconds() / 60
    if elapsed > 100: # Match Over
        return 0.0 # Assuming we don't know result, safe default
        
    # Normalized Time (0 to 1)
    t = elapsed / 90.0
    
    # Simulation Logic:
    # If bet is DRAW: Value INCREASES as time passes (0-0 scenario)
    # If bet is WIN: Value DECREASES (needs a goal)
    
    volatility = random.uniform(0.98, 1.02) # Small flicker
    
    if bet_type == 'D':
        # Draw probability starts at ~25% (Odds 4.0) and goes to 100% (Odds 1.0)
        # Value = Stake * (Original_Prob / Current_Prob) ?? 
        # Actually simpler: Linear interpolate towards Profit
        
        # If it's a Draw, value creeps UP towards max return
        potential_win = stake * initial_odds
        current_value = stake + (potential_win - stake) * (t ** 0.5) # Square root curve (faster value late game)
        return current_value * volatility * 0.95
    
    else:
        # Home/Away Win: Value creeps DOWN (assuming 0-0)
        # Decay function
        decay = 1 - (t ** 2) # Slow drop then fast
        return stake * decay * volatility * 0.95

