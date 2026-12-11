
from datetime import datetime
from typing import Optional

def calculate_cashout_value(stake: float, initial_odds: float, bet_type: str, match_date: datetime,
                            now: Optional[datetime] = None) -> float:
    """
    Deterministic cash-out value (virtual money). The same inputs always give the same value.

    Let t = minutes since kick-off / 90, potential = stake * initial_odds, and 0.95 the bookmaker margin.
    - Before kick-off:        value = 0.95 * stake
    - Draw bet, in play:      value = 0.95 * (stake + (potential - stake) * sqrt(t))
    - Home/away bet, in play: value = 0.95 * stake * (1 - t^2)
    - More than 100 minutes after kick-off the result is unknown, so the value is 0.0.
    Assumption: the game is still 0-0, so a draw gains value as time passes and a win bet loses it.
    `now` defaults to the current UTC time; pass it to price a bet at a fixed moment.
    """
    now = now or datetime.utcnow()
    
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
    
    if bet_type == 'D':
        # Draw probability starts at ~25% (Odds 4.0) and goes to 100% (Odds 1.0)
        # Value = Stake * (Original_Prob / Current_Prob) ?? 
        # Actually simpler: Linear interpolate towards Profit
        
        # If it's a Draw, value creeps UP towards max return
        potential_win = stake * initial_odds
        current_value = stake + (potential_win - stake) * (t ** 0.5) # Square root curve (faster value late game)
        return current_value * 0.95
    
    else:
        # Home/Away Win: Value creeps DOWN (assuming 0-0)
        # Decay function
        decay = 1 - (t ** 2) # Slow drop then fast
        return stake * decay * 0.95

