"""
Simultaneous Kelly Criterion Solver

Implements mathematically optimal stake sizing for multiple concurrent bets.
Standard Kelly formulas assume a single bet, which can lead to over-betting
when multiple bets are placed simultaneously.

This solver uses constrained optimization to maximize expected log growth
while respecting portfolio constraints.

References:
- Thorp, E. (1997). "The Kelly Criterion in Blackjack Sports Betting, and the Stock Market"
- MacLean, L. & Ziemba, W. (2013). "Handbook of the Fundamentals of Financial Decision Making"
"""

import numpy as np
from scipy.optimize import minimize, LinearConstraint
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class SimultaneousKellySolver:
    """
    Solves for optimal bet sizing when multiple bets are placed simultaneously.
    
    The solver maximizes expected log growth of bankroll:
        max E[log(1 + Σ f_i * X_i)]
    
    Subject to constraints:
        - Σ f_i ≤ max_total_fraction (e.g., 0.25 for quarter Kelly)
        - f_i ≥ 0 for all i
        - f_i ≤ max_single_bet for all i
    
    Where:
        f_i = fraction of bankroll on bet i
        X_i = net return of bet i (odds - 1 if win, -1 if lose)
    """
    
    def __init__(
        self,
        max_total_fraction: float = 0.25,
        max_single_bet: float = 0.10,
        n_scenarios: int = 10000,
        kelly_fraction: float = 1.0
    ):
        """
        Initialize the Kelly Solver.
        
        Args:
            max_total_fraction: Maximum total capital to risk across all bets
                               (default 0.25 = quarter Kelly for safety)
            max_single_bet: Maximum capital to risk on any single bet
                           (default 0.10 = 10% cap per bet)
            n_scenarios: Number of Monte Carlo scenarios for optimization
                        (more = more accurate but slower)
            kelly_fraction: Fractional Kelly multiplier (1.0 = full Kelly,
                           0.5 = half Kelly, 0.25 = quarter Kelly)
        """
        self.max_total_fraction = max_total_fraction
        self.max_single_bet = max_single_bet
        self.n_scenarios = n_scenarios
        self.kelly_fraction = kelly_fraction
        
    def solve(self, bets: List[Dict]) -> Dict[str, float]:
        """
        Solve for optimal stake fractions across multiple bets.
        
        Args:
            bets: List of bet dictionaries, each containing:
                - 'id': unique identifier (str)
                - 'prob': estimated win probability (float, 0-1)
                - 'odds': decimal odds (float, > 1.0)
                - 'edge': (optional) pre-calculated edge
                
        Returns:
            Dict mapping bet_id -> optimal fraction of bankroll
            
        Example:
            >>> solver = SimultaneousKellySolver(max_total_fraction=0.25)
            >>> bets = [
            ...     {'id': 'match1', 'prob': 0.55, 'odds': 2.0},
            ...     {'id': 'match2', 'prob': 0.48, 'odds': 2.2},
            ... ]
            >>> fractions = solver.solve(bets)
            >>> print(fractions)
            {'match1': 0.05, 'match2': 0.028}
        """
        if not bets:
            return {}
        
        # Filter out negative edge bets (should never bet on these)
        valid_bets = []
        for bet in bets:
            implied_prob = 1 / bet['odds']
            edge = bet.get('edge', bet['prob'] - implied_prob)
            if edge > 0:
                bet['edge'] = edge
                valid_bets.append(bet)
            else:
                logger.info(f"Skipping bet {bet['id']}: negative edge {edge:.4f}")
        
        if not valid_bets:
            logger.warning("No positive edge bets found")
            return {bet['id']: 0.0 for bet in bets}
        
        n = len(valid_bets)
        
        # Objective function: -E[log(1 + sum(f_i * X_i))]
        # We negate because scipy minimizes
        def negative_expected_log_growth(fractions):
            """
            Monte Carlo estimate of expected log growth.
            
            For each scenario, we simulate outcomes for all bets
            and calculate the resulting bankroll.
            """
            total_log_growth = 0.0
            
            for _ in range(self.n_scenarios):
                # Start with full bankroll
                bankroll_multiplier = 1.0
                
                # Simulate outcome for each bet
                for i, bet in enumerate(valid_bets):
                    f_i = fractions[i]
                    
                    # Bernoulli trial: win with probability p
                    win = np.random.random() < bet['prob']
                    
                    if win:
                        # Win: gain f_i * (odds - 1)
                        bankroll_multiplier += f_i * (bet['odds'] - 1)
                    else:
                        # Lose: lose f_i
                        bankroll_multiplier -= f_i
                
                # Prevent log(0) for bankrupt scenarios
                # (shouldn't happen with proper constraints, but safety first)
                bankroll_multiplier = max(bankroll_multiplier, 1e-10)
                
                total_log_growth += np.log(bankroll_multiplier)
            
            # Average over all scenarios
            expected_log_growth = total_log_growth / self.n_scenarios
            
            return -expected_log_growth  # Negate for minimization
        
        # Initial guess: proportional to edge, normalized
        # This is a good starting point close to the optimal solution
        edges = np.array([bet['edge'] for bet in valid_bets])
        odds = np.array([bet['odds'] for bet in valid_bets])
        
        # Exact Kelly initialization: f_i = (edge * odds) / (odds - 1)
        initial = (edges * odds) / (odds - 1.0)
        initial = initial * self.kelly_fraction  # Apply fractional Kelly
        
        # Normalize to respect total constraint
        if np.sum(initial) > self.max_total_fraction:
            initial = initial * (self.max_total_fraction / np.sum(initial))
        
        # Clip to individual bet limit
        initial = np.clip(initial, 0, self.max_single_bet)
        
        # Constraints
        constraints = [
            # Sum of fractions ≤ max_total_fraction
            LinearConstraint(
                np.ones(n),
                lb=0,
                ub=self.max_total_fraction
            )
        ]
        
        # Bounds: 0 ≤ f_i ≤ max_single_bet
        bounds = [(0, self.max_single_bet) for _ in range(n)]
        
        # Optimize
        logger.info(f"Optimizing stakes for {n} bets...")
        logger.debug(f"Initial guess: {initial}")
        
        result = minimize(
            negative_expected_log_growth,
            x0=initial,
            method='SLSQP',  # Sequential Least Squares Programming
            bounds=bounds,
            constraints=constraints,
            options={
                'maxiter': 1000,
                'ftol': 1e-8
            }
        )
        
        if not result.success:
            logger.warning(f"Optimization failed: {result.message}")
            logger.warning("Falling back to simple Kelly sizing")
            # Fallback: use initial guess
            optimal_fractions = initial
        else:
            optimal_fractions = result.x
            logger.info(f"Optimization successful. Expected log growth: {-result.fun:.6f}")
        
        # Build result dictionary
        result_dict = {}
        valid_bet_idx = 0
        for bet in bets:
            if bet in valid_bets:
                result_dict[bet['id']] = float(optimal_fractions[valid_bet_idx])
                valid_bet_idx += 1
            else:
                result_dict[bet['id']] = 0.0
        
        # Log results
        total_allocation = sum(result_dict.values())
        logger.info(f"Total allocation: {total_allocation:.2%} of bankroll")
        for bet in valid_bets:
            frac = result_dict[bet['id']]
            logger.info(
                f"  {bet['id']}: {frac:.3%} "
                f"(edge: {bet['edge']:+.3%}, odds: {bet['odds']:.2f})"
            )
        
        return result_dict
    
    def solve_with_covariance(
        self,
        bets: List[Dict],
        covariance_matrix: Optional[np.ndarray] = None
    ) -> Dict[str, float]:
        """
        Solve for optimal stakes accounting for correlation between bets.
        
        This is useful when betting on related matches (e.g., same league,
        related teams, or correlated markets).
        
        Args:
            bets: List of bet dictionaries
            covariance_matrix: Covariance matrix of bet outcomes (n x n)
                              If None, assumes independence
        
        Returns:
            Dict mapping bet_id -> optimal fraction
            
        Note:
            For independent bets, covariance matrix is diagonal.
            For correlated bets (e.g., "Team A wins" and "Team A over 1.5 goals"),
            you'd have positive covariance.
        """
        if not bets:
            return {}
        if covariance_matrix is None:
            return self.solve(bets)

        # Covariance-adjusted Markowitz-Kelly approximation:
        # maximize mu^T f - 0.5 * f^T Sigma f subject to 0 <= f_i <= max_single_bet, sum(f) <= max_total_fraction
        cov = np.asarray(covariance_matrix, dtype=float)
        n = len(bets)
        if cov.shape != (n, n):
            raise ValueError(f"covariance_matrix shape {cov.shape} does not match {n} bets")
        # Symmetrize & add small ridge for numerical PSD stability
        cov = 0.5 * (cov + cov.T) + np.eye(n) * 1e-6

        mu = np.array([max(0.0, b["prob"] * b["odds"] - 1.0) for b in bets], dtype=float)
        if np.all(mu <= 0):
            return {b["id"]: 0.0 for b in bets}

        def neg_obj(f: np.ndarray) -> float:
            return float(-(mu @ f) + 0.5 * (f @ cov @ f) / max(self.kelly_fraction, 1e-6))

        x0 = np.array([
            min(self.max_single_bet, max(0.0, self.kelly_fraction * (b["prob"] * b["odds"] - 1.0) / max(b["odds"] - 1.0, 1e-6)))
            if b["odds"] > 1.0 else 0.0
            for b in bets
        ], dtype=float)
        if x0.sum() > self.max_total_fraction and x0.sum() > 0:
            x0 *= self.max_total_fraction / x0.sum()

        bounds = [(0.0, self.max_single_bet if mu[i] > 0 else 0.0) for i in range(n)]
        constraints = [LinearConstraint(np.ones(n), lb=0.0, ub=self.max_total_fraction)]
        res = minimize(neg_obj, x0=x0, method="SLSQP", bounds=bounds, constraints=constraints, options={"ftol": 1e-9, "maxiter": 500})
        fracs = res.x if res.success else x0
        return {bets[i]["id"]: float(max(0.0, fracs[i])) for i in range(n)}
    
    def get_kelly_multiplier_recommendation(
        self,
        risk_tolerance: str = "medium"
    ) -> float:
        """
        Get recommended Kelly fraction based on risk tolerance.
        
        Args:
            risk_tolerance: 'conservative', 'medium', or 'aggressive'
        
        Returns:
            Recommended kelly_fraction value
        """
        recommendations = {
            'conservative': 0.25,  # Quarter Kelly
            'medium': 0.5,  # Half Kelly (recommended default)
            'aggressive': 1.0   # Full Kelly (high variance)
        }
        
        return recommendations.get(risk_tolerance.lower(), 0.5)


# Convenience functions

def optimize_stakes(
    bets: List[Dict],
    bankroll: float,
    max_total_fraction: float = 0.25,
    kelly_fraction: float = 0.5
) -> Dict[str, float]:
    """
    Convenience function to get stake amounts (not fractions).
    
    Args:
        bets: List of bet info dicts
        bankroll: Current bankroll in currency units
        max_total_fraction: Max fraction of bankroll to risk
        kelly_fraction: Fractional Kelly (0.5 = half Kelly)
    
    Returns:
        Dict mapping bet_id -> stake amount in currency units
    """
    solver = SimultaneousKellySolver(
        max_total_fraction=max_total_fraction,
        kelly_fraction=kelly_fraction
    )
    
    fractions = solver.solve(bets)
    
    # Convert fractions to absolute stakes
    stakes = {
        bet_id: fraction * bankroll
        for bet_id, fraction in fractions.items()
    }
    
    return stakes


if __name__ == "__main__":
    # Example usage and testing
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*70)
    print("SIMULTANEOUS KELLY SOLVER - EXAMPLE")
    print("="*70)
    
    # Example: 3 concurrent bets
    bets = [
        {'id': 'Man Utd vs Liverpool', 'prob': 0.55, 'odds': 2.0},
        {'id': 'Arsenal vs Chelsea', 'prob': 0.48, 'odds': 2.2},
        {'id': 'Real Madrid vs Barcelona', 'prob': 0.60, 'odds': 1.9},
    ]
    
    bankroll = 1000.0
    
    print(f"\nBankroll: ${bankroll:.2f}")
    print(f"\nBets to evaluate:")
    for bet in bets:
        implied = 1 / bet['odds']
        edge = bet['prob'] - implied
        print(f"  - {bet['id']}")
        print(f"    Probability: {bet['prob']:.2%}, Odds: {bet['odds']:.2f}")
        print(f"    Edge: {edge:+.2%}")
    
    # Solve with quarter Kelly
    solver = SimultaneousKellySolver(max_total_fraction=0.25, kelly_fraction=0.5)
    fractions = solver.solve(bets)
    
    print(f"\n{'='*70}")
    print("OPTIMAL STAKES (Half Kelly, 25% max total)")
    print("="*70)
    
    total_staked = 0
    for bet in bets:
        frac = fractions[bet['id']]
        stake = frac * bankroll
        total_staked += stake
        print(f"\n{bet['id']}:")
        print(f"  Stake: ${stake:.2f} ({frac:.2%} of bankroll)")
    
    print(f"\nTotal staked: ${total_staked:.2f} ({total_staked/bankroll:.2%} of bankroll)")
    print("="*70 + "\n")
