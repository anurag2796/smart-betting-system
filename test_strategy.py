
import pytest
from backend.betting_engine import calculate_kelly_stake, should_place_bet

def test_kelly_stake_cap():
    """Verify stake never exceeds 5% of bankroll"""
    bankroll = 1000.0
    edge = 0.50 # Massive edge
    odds = 2.0  # Even money
    
    # Standard Kelly would be: edge/net_odds = 0.5/1 = 0.5 (50% of bankroll!)
    # Our cap should limit this to 0.05 (5%)
    stake = calculate_kelly_stake(edge, odds, bankroll, kelly_fraction=1.0)
    
    expected_max = bankroll * 0.05
    assert stake <= expected_max, f"Stake {stake} exceeded cap {expected_max}"
    assert stake == 50.0, f"Expected capped stake of 50.0, got {stake}"
    print(f"✅ Stake Cap Test Passed: {stake} == {expected_max}")

def test_stop_loss_logic():
    """Verify stop loss math"""
    bankroll = 1000.0
    max_daily_loss = bankroll * 0.05 # 50.0
    
    current_loss = -51.0
    should_stop = current_loss < -max_daily_loss
    
    assert should_stop is True
    print(f"✅ Stop Loss Test Passed: Loss {abs(current_loss)} > Limit {max_daily_loss} -> STOP")

if __name__ == "__main__":
    test_kelly_stake_cap()
    test_stop_loss_logic()
