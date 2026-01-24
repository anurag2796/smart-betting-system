"""
Unit tests for Simultaneous Kelly Criterion Solver
"""

import sys
sys.path.append('/Users/anurag/codebase/ml/smart_bets')

from backend.services.kelly_solver import SimultaneousKellySolver, optimize_stakes
import numpy as np


def test_basic_solver():
    """Test basic solver functionality."""
    print("\n" + "="*70)
    print("TEST 1: Basic Solver Functionality")
    print("="*70)
    
    bets = [
        {'id': 'bet1', 'prob': 0.55, 'odds': 2.0},
        {'id': 'bet2', 'prob': 0.60, 'odds': 1.8},
    ]
    
    solver = SimultaneousKellySolver(max_total_fraction=0.25, kelly_fraction=0.5)
    fractions = solver.solve(bets)
    
    print(f"\nInput bets: {len(bets)}")
    print(f"Returned fractions: {len(fractions)}")
    
    assert len(fractions) == len(bets), "Should return fraction for each bet"
    
    total = sum(fractions.values())
    print(f"Total allocation: {total:.3%}")
    
    assert total <= 0.25, f"Total should be ≤ 25%, got {total:.3%}"
    
    for bet_id, frac in fractions.items():
        print(f"  {bet_id}: {frac:.3%}")
        assert frac >= 0, f"Fraction should be non-negative"
        assert frac <= 0.10, f"Individual fraction should be ≤ 10%"
    
    print("✅ PASSED\n")


def test_negative_edge():
    """Test that negative edge bets are rejected."""
    print("="*70)
    print("TEST 2: Negative Edge Handling")
    print("="*70)
    
    bets = [
        {'id': 'good_bet', 'prob': 0.55, 'odds': 2.0},  # +5% edge
        {'id': 'bad_bet', 'prob': 0.40, 'odds': 2.0},   # -10% edge
    ]
    
    solver = SimultaneousKellySolver()
    fractions = solver.solve(bets)
    
    print(f"\nGood bet fraction: {fractions['good_bet']:.3%}")
    print(f"Bad bet fraction: {fractions['bad_bet']:.3%}")
    
    assert fractions['good_bet'] > 0, "Good bet should have positive fraction"
    assert fractions['bad_bet'] == 0, "Bad bet should have zero fraction"
    
    print("✅ PASSED\n")


def test_edge_cases():
    """Test edge cases."""
    print("="*70)
    print("TEST 3: Edge Cases")
    print("="*70)
    
    # Empty bet list
    solver = SimultaneousKellySolver()
    fractions = solver.solve([])
    assert fractions == {}, "Empty bets should return empty dict"
    print("✅ Empty bets handled correctly")
    
    # Single bet
    single_bet = [{'id': 'only_bet', 'prob': 0.60, 'odds': 2.0}]
    fractions = solver.solve(single_bet)
    assert len(fractions) == 1, "Single bet should return single fraction"
    assert fractions['only_bet'] > 0, "Valid single bet should have positive fraction"
    print(f"✅ Single bet: {fractions['only_bet']:.3%}")
    
    # Very high edge (should cap at max limits)
    high_edge_bet = [{'id': 'sure_thing', 'prob': 0.99, 'odds': 1.5}]
    fractions = solver.solve(high_edge_bet)
    assert fractions['sure_thing'] <= 0.10, "Should respect 10% individual cap"
    print(f"✅ High edge capped: {fractions['sure_thing']:.3%}")
    
    print("✅ PASSED\n")


def test_stake_optimization():
    """Test the optimize_stakes convenience function."""
    print("="*70)
    print("TEST 4: Stake Optimization (Absolute Amounts)")
    print("="*70)
    
    bets = [
        {'id': 'match1', 'prob': 0.55, 'odds': 2.0},
        {'id': 'match2', 'prob': 0.50, 'odds': 2.1},
    ]
    
    bankroll = 1000.0
    stakes = optimize_stakes(bets, bankroll, max_total_fraction=0.20, kelly_fraction=0.5)
    
    print(f"\nBankroll: ${bankroll:.2f}")
    total_staked = sum(stakes.values())
    print(f"Total staked: ${total_staked:.2f} ({total_staked/bankroll:.1%})")
    
    for bet_id, stake in stakes.items():
        print(f"  {bet_id}: ${stake:.2f}")
        assert stake >= 0, "Stakes should be non-negative"
        assert stake <= bankroll * 0.10, "Individual stake ≤ 10% of bankroll"
    
    assert total_staked <= bankroll * 0.20, "Total stakes ≤ 20% of bankroll"
    
    print("✅ PASSED\n")


def test_fractional_kelly():
    """Test different Kelly fractions."""
    print("="*70)
    print("TEST 5: Fractional Kelly Comparison")
    print("="*70)
    
    bets = [
        {'id': 'test_bet', 'prob': 0.55, 'odds': 2.0},  # 5% edge
    ]
    
    kelly_fractions = [0.25, 0.5, 1.0]
    
    print("\nSame bet with different Kelly fractions:")
    for kf in kelly_fractions:
        solver = SimultaneousKellySolver(kelly_fraction=kf)
        fractions = solver.solve(bets)
        print(f"  Kelly {kf:.2f}: {fractions['test_bet']:.3%}")
    
    # Verify that higher Kelly fraction = higher stake
    solver_quarter = SimultaneousKellySolver(kelly_fraction=0.25)
    solver_half = SimultaneousKellySolver(kelly_fraction=0.5)
    solver_full = SimultaneousKellySolver(kelly_fraction=1.0)
    
    frac_quarter = solver_quarter.solve(bets)['test_bet']
    frac_half = solver_half.solve(bets)['test_bet']
    frac_full = solver_full.solve(bets)['test_bet']
    
    assert frac_quarter < frac_half < frac_full, "Higher Kelly → higher stakes"
    
    print("✅ PASSED\n")


def test_constraint_satisfaction():
    """Test that all constraints are satisfied."""
    print("="*70)
    print("TEST 6: Constraint Satisfaction")
    print("="*70)
    
    # Many bets that together might exceed limits
    bets = [
        {'id': f'bet_{i}', 'prob': 0.52 + i*0.01, 'odds': 2.0}
        for i in range(15)
    ]
    
    max_total = 0.25
    max_single = 0.10
    
    solver = SimultaneousKellySolver(
        max_total_fraction=max_total,
        max_single_bet=max_single
    )
    fractions = solver.solve(bets)
    
    total = sum(fractions.values())
    max_individual = max(fractions.values())
    
    print(f"\n{len(bets)} bets evaluated")
    print(f"Total allocation: {total:.3%} (max: {max_total:.1%})")
    print(f"Max individual: {max_individual:.3%} (max: {max_single:.1%})")
    
    assert total <= max_total + 1e-6, f"Total constraint violated: {total:.3%} > {max_total:.1%}"
    assert max_individual <= max_single + 1e-6, f"Individual constraint violated"
    
    print("✅ PASSED\n")


def run_all_tests():
    """Run all unit tests."""
    print("\n" + "="*70)
    print("SIMULTANEOUS KELLY SOLVER - UNIT TESTS")
    print("="*70)
    
    tests = [
        test_basic_solver,
        test_negative_edge,
        test_edge_cases,
        test_stake_optimization,
        test_fractional_kelly,
        test_constraint_satisfaction,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"❌ FAILED: {e}\n")
            failed += 1
        except Exception as e:
            print(f"❌ ERROR: {e}\n")
            failed += 1
    
    print("="*70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*70)
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! ✅\n")
    else:
        print(f"\n⚠️ {failed} test(s) failed ❌\n")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
