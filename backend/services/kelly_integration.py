"""
Simultaneous Kelly Criterion Integration - Wrapper for betting_engine.py

This module provides a new implementation of find_and_place_bets() that uses
batch optimization with the SimultaneousKellySolver.
"""

from datetime import datetime
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload, contains_eager
import logging
import yaml

logger = logging.getLogger(__name__)


async def find_and_place_bets_optimized(session, wallet, pending_bets_count, matches):
    """
    Optimized betting function using SimultaneousKellySolver for batch optimization.
    
    Instead of placing bets sequentially (each treated independently), this function:
    1. Collects all potential value bets
    2. Solves for optimal stake allocation across ALL bets simultaneously  
    3. Places bets with optimized stakes
    
    Args:
        session: Database session
        wallet: Wallet object
        pending_bets_count: Number of currently pending bets
        matches: List of matches to evaluate
    
    Returns:
        (bets_placed, bets_rejected) tuple
    """
    from .database import Bet
    from .ml_model import predict_proba
    from .fpl_engine import get_team_status
    from .betting_engine import (
        calculate_implied_prob, should_place_bet,
        KELLY_SOLVER, MAX_SIMULTANEOUS_BETS, FPL_CONFIG, BET_SIZING_CONFIG
    )
    
    max_new_bets = MAX_SIMULTANEOUS_BETS - pending_bets_count
    
    # PHASE 1: Collect all potential value bets
    potential_bets = []
    bets_rejected = 0
    
    logger.info(f"\n{'='*70}")
    logger.info(f"🎲 BATCH KELLY OPTIMIZATION - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"💰 Bankroll: ${wallet.balance:.2f}")
    logger.info(f"📊 Pending Bets: {pending_bets_count}/{MAX_SIMULTANEOUS_BETS}")
    logger.info(f"🎯 Available Slots: {max_new_bets}")
    logger.info(f"{'='*70}\n")
    
    for m in matches:
        if len(potential_bets) >= max_new_bets:
            logger.info(f"✋ Reached maximum new bets limit ({max_new_bets}). Stopping evaluation.")
            break
        
        # Check if we already bet on this match
        stmt_bet = select(Bet).filter(Bet.match_id == m.id)
        res_bet = await session.execute(stmt_bet)
        existing_bet = res_bet.scalars().first()
        
        if existing_bet:
            continue
        
        # Predict
        odds = m.odds
        if not odds:
            continue
        
        model_probs = predict_proba(
            odds.home_win, odds.draw, odds.away_win,
            m.home_recent_points, m.away_recent_points,
            m.home_goals_scored, m.home_goals_conceded,
            m.away_goals_scored, m.away_goals_conceded,
            m.home_attack_strength, m.away_attack_strength
        )
        
        if not model_probs:
            continue
        
        # FPL Integration
        home_status = get_team_status(m.home_team.name)
        away_status = get_team_status(m.away_team.name)
        
        # Calculate edges for all outcomes
        edge_h = model_probs.get('H', 0) - calculate_implied_prob(odds.home_win)
        edge_d = model_probs.get('D', 0) - calculate_implied_prob(odds.draw)
        edge_a = model_probs.get('A', 0) - calculate_implied_prob(odds.away_win)
        
        best_edge = max(edge_h, edge_d, edge_a)
        selection = 'H' if edge_h == best_edge else ('D' if edge_d == best_edge else 'A')
        model_prob = model_probs.get(selection, 0)
        
        # Apply edge filter
        should_bet, reason = should_place_bet(best_edge, model_prob)
        
        match_info = f"{m.home_team.name} vs {m.away_team.name}"
        logger.info(f"\n--- EVALUATING: {match_info} ---")
        logger.info(f"Date: {m.date}")
        logger.info(f"Odds: H={odds.home_win:.2f} D={odds.draw:.2f} A={odds.away_win:.2f}")
        logger.info(f"Model Probs: H={model_probs.get('H', 0):.3f} D={model_probs.get('D', 0):.3f} A={model_probs.get('A', 0):.3f}")
        logger.info(f"Edges: H={edge_h:+.3f} D={edge_d:+.3f} A={edge_a:+.3f}")
        logger.info(f"Best: {selection} with edge {best_edge:+.3f}")
        
        if not should_bet:
            logger.info(f"❌ REJECTED: {reason}")
            bets_rejected += 1
            continue
        
        # Add to potential bets for batch optimization
        selected_odds = odds.home_win if selection == 'H' else (odds.draw if selection == 'D' else odds.away_win)
        
        # Calculate injury multiplier
        stake_multiplier = 1.0
        if selection == 'H':
            if home_status['key_injuries']:
                stake_multiplier *= FPL_CONFIG['injury_penalty_multiplier']
                logger.info(f"⚠️ Home team injuries - adjusting by {FPL_CONFIG['injury_penalty_multiplier']}x")
            if away_status['key_injuries']:
                stake_multiplier *= FPL_CONFIG['injury_bonus_multiplier']
                logger.info(f"✅ Away team injuries - adjusting by {FPL_CONFIG['injury_bonus_multiplier']}x")
        elif selection == 'A':
            if away_status['key_injuries']:
                stake_multiplier *= FPL_CONFIG['injury_penalty_multiplier']
                logger.info(f"⚠️ Away team injuries - adjusting by {FPL_CONFIG['injury_penalty_multiplier']}x")
            if home_status['key_injuries']:
                stake_multiplier *= FPL_CONFIG['injury_bonus_multiplier']
                logger.info(f"✅ Home team injuries - adjusting by {FPL_CONFIG['injury_bonus_multiplier']}x")
        
        bet_id = f"match_{m.id}_{selection}"
        potential_bets.append({
            'id': bet_id,
            'match': m,
            'selection': selection,
            'prob': model_prob,
            'odds': selected_odds,
            'edge': best_edge,
            'stake_multiplier': stake_multiplier,
            'match_info': match_info
        })
        
        logger.info(f"✅ ADDED TO BATCH (will optimize together)")
    
    # PHASE 2: Batch optimize stakes using SimultaneousKellySolver
    if not potential_bets:
        logger.info(f"\n{'='*70}")
        logger.info(f"📊 NO BETS TO PLACE - No value opportunities found")
        logger.info(f"{'='*70}\n")
        return 0, bets_rejected
    
    logger.info(f"\n{'='*70}")
    logger.info(f"🔬 SOLVING FOR OPTIMAL STAKES ({len(potential_bets)} bets)")
    logger.info(f"{'='*70}\n")
    
    # Prepare bets for solver (without injury adjustments first)
    solver_bets = [
        {
            'id': bet['id'],
            'prob': bet['prob'],
            'odds': bet['odds'],
            'edge': bet['edge']
        }
        for bet in potential_bets
    ]
    
    # Solve for optimal fractions
    optimal_fractions = KELLY_SOLVER.solve(solver_bets)
    
    # PHASE 3: Place bets with optimized stakes
    bets_placed = 0
    total_staked = 0
    
    logger.info(f"\n{'='*70}")
    logger.info(f"💵 PLACING OPTIMIZED BETS")
    logger.info(f"{'='*70}\n")
    
    for bet_info in potential_bets:
        bet_id = bet_info['id']
        optimal_fraction = optimal_fractions.get(bet_id, 0.0)
        
        # Apply injury multiplier to the optimized fraction
        adjusted_fraction = optimal_fraction * bet_info['stake_multiplier']
        
        # Convert to stake amount
        bal_f = float(wallet.balance)
        stake = adjusted_fraction * bal_f
        
        # Apply minimum stake logic
        min_stake = BET_SIZING_CONFIG['min_stake']
        min_dust = BET_SIZING_CONFIG['min_dust_threshold']
        
        if stake < min_stake:
            if stake > min_dust:
                stake = min_stake  # Round up to minimum
            else:
                logger.warning(f"⚠️ Stake too small for {bet_info['match_info']}: ${stake:.2f} < ${min_dust:.2f}, skipping")
                continue
        
        # Cap at available bankroll
        if stake > bal_f:
            stake = bal_f
            logger.warning(f"⚠️ Stake capped at remaining bankroll: ${stake:.2f}")
        
        if stake <= 0:
            logger.warning(f"❌ Zero stake for {bet_info['match_info']}, skipping")
            continue
        
        # Calculate EV
        expected_value = (bet_info['prob'] * (bet_info['odds'] - 1)) - (1 - bet_info['prob'])
        kelly_percentage = (stake / bal_f) * 100
        
        logger.info(f"\n✅ PLACING BET: {bet_info['match_info']}")
        logger.info(f"   Selection: {bet_info['selection']} @ {bet_info['odds']:.2f}")
        logger.info(f"   Optimal Fraction: {optimal_fraction:.3%}")
        logger.info(f"   Injury Adjustment: {bet_info['stake_multiplier']:.2f}x")
        logger.info(f"   Final Stake: ${stake:.2f} ({kelly_percentage:.1f}% of bankroll)")
        logger.info(f"   Edge: {bet_info['edge']:+.3%}")
        logger.info(f"   Expected Value: {expected_value:+.3f}")
        
        # Create and save bet
        new_bet = Bet(
            match_id=bet_info['match'].id,
            bet_type=bet_info['selection'],
            stake=stake,
            odds_taken=bet_info['odds'],
            status="PENDING",
            profit=0.0
        )
        
        from decimal import Decimal, ROUND_HALF_UP
        wallet.balance = Decimal(str(wallet.balance)) - Decimal(str(stake)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_staked += stake
        session.add(new_bet)
        bets_placed += 1
    
    logger.info(f"\n{'='*70}")
    logger.info(f"📊 BATCH SUMMARY:")
    logger.info(f"   Bets Evaluated: {len(matches)}")
    logger.info(f"   Bets Rejected: {bets_rejected}")
    logger.info(f"   Bets Placed: {bets_placed}")
    logger.info(f"   Total Staked: ${total_staked:.2f} ({(total_staked/(float(wallet.balance) + total_staked))*100:.1f}% of initial bankroll)")
    logger.info(f"   New Bankroll: ${wallet.balance:.2f}")
    logger.info(f"   Total Pending: {pending_bets_count + bets_placed}/{MAX_SIMULTANEOUS_BETS}")
    logger.info(f"{'='*70}\n")
    
    return bets_placed, bets_rejected
