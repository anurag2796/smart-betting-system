from datetime import datetime
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from .database import AsyncSessionLocal, SyncSessionLocal, Bet, Match, Odds, Wallet, Team
from .ml_model import predict_proba_async as predict_proba, predict_row
from .fpl_engine import get_team_status
from .services.kelly_solver import SimultaneousKellySolver, optimize_stakes
from .betting.value_scorer import ValueScorer
import copy
import numpy as np
import asyncio
import logging
import yaml

# Configure logging for bet decisions
logger = logging.getLogger(__name__)

# ========== CONFIGURATION LOADING ==========
# Used when the YAML file is missing or unreadable. Mirrors config/betting_config.yaml.
default_config = {
    "kelly_solver": {
        "use_batch_optimization": True,
        "kelly_fraction": 0.25,
        "max_total_fraction": 0.25,
        "max_single_bet": 0.10,
        "n_scenarios": 10000,
    },
    "risk_management": {
        "min_edge_threshold": 0.05,
        "min_probability": 0.20,
        "max_probability": 0.80,
        "min_confidence": 0.60,
        "max_simultaneous_bets": 10,
        "min_bankroll_threshold": 0.5,
        "starting_bankroll": 1000.0,
    },
    "bet_sizing": {"min_stake": 5.0, "min_dust_threshold": 2.0},
    "fpl_adjustments": {"injury_penalty_multiplier": 0.5, "injury_bonus_multiplier": 1.2},
}


def load_config():
    """Load betting configuration from YAML file."""
    base_config_path = Path(__file__).parent / "config" / "betting_config.yaml"
    local_config_path = Path(__file__).parent / "config" / "betting_config.local.yaml"
    
    config = {}
    
    # Load base config
    try:
        if base_config_path.exists():
            with open(base_config_path, 'r') as f:
                config = yaml.safe_load(f)
                logger.info(f"✅ Loaded base configuration from {base_config_path}")
        else:
            logger.warning(f"⚠️ Base config file not found at {base_config_path}, using defaults")
            return copy.deepcopy(default_config)
            
        # Load local override
        if local_config_path.exists():
            with open(local_config_path, 'r') as f:
                local_config = yaml.safe_load(f)
                # Deep merge simple (top level)
                config.update(local_config)
                logger.info(f"✅ Loaded LOCAL configuration override from {local_config_path}")
                
        return config
    except Exception as e:
        logger.error(f"❌ Error loading config: {e}, using defaults")
        return copy.deepcopy(default_config)

# Load configuration
CONFIG = load_config()

# Extract config values for easy access
KELLY_CONFIG = CONFIG['kelly_solver']
RISK_CONFIG = CONFIG['risk_management']
BET_SIZING_CONFIG = CONFIG['bet_sizing']
FPL_CONFIG = CONFIG['fpl_adjustments']

# Create Kelly Solver instance
KELLY_SOLVER = SimultaneousKellySolver(
    max_total_fraction=KELLY_CONFIG['max_total_fraction'],
    max_single_bet=KELLY_CONFIG['max_single_bet'],
    n_scenarios=KELLY_CONFIG['n_scenarios'],
    kelly_fraction=KELLY_CONFIG['kelly_fraction']
)

# Legacy constants (kept for backtest compatibility)
MIN_EDGE_THRESHOLD = RISK_CONFIG['min_edge_threshold']
KELLY_FRACTION = KELLY_CONFIG['kelly_fraction']
MAX_SIMULTANEOUS_BETS = RISK_CONFIG['max_simultaneous_bets']
MIN_BANKROLL_THRESHOLD = RISK_CONFIG['min_bankroll_threshold']
STARTING_BANKROLL = RISK_CONFIG['starting_bankroll']
MIN_CONFIDENCE = MIN_EDGE_THRESHOLD
STAKE_PERCENT = 0.05

# Initialize Value Scorer
scorer = ValueScorer(
    edge_weight=0.35, 
    confidence_weight=0.25, 
    consistency_weight=0.20,
    h2h_weight=0.10,
    odds_value_weight=0.10
)

async def get_wallet(session: AsyncSession, owner: str = "System"):
    """The engine's bets are saved with source "System", so they use the System wallet, never the User one."""
    result = await session.execute(select(Wallet).where(Wallet.owner == owner))
    wallet = result.scalars().first()
    if not wallet:
        wallet = Wallet(balance=1000.0, owner=owner)
        session.add(wallet)
        await session.commit()
    return wallet

def calculate_implied_prob(odds):
    """Convert decimal odds to implied probability."""
    if odds and odds > 0:
        return 1 / odds
    return 0

def calculate_kelly_stake(edge: float, odds: float, bankroll: float, kelly_fraction: float = KELLY_FRACTION) -> float:
    """
    Calculate optimal stake using exact Kelly Criterion with fractional protection.

    Args:
        edge: Probability edge (model_prob - 1 / odds)
        odds: Decimal odds (> 1.0)
        bankroll: Current bankroll
        kelly_fraction: Fraction of Kelly to bet (default 0.25 = Quarter Kelly)

    Returns:
        Stake amount in currency units
    """
    if edge <= 0 or odds <= 1 or bankroll <= 0:
        return 0.0

    # Exact Kelly: f* = (p * odds - 1) / (odds - 1).
    # With probability edge e = p - 1/odds, p * odds - 1 = e * odds.
    optimal_fraction = (edge * odds) / (odds - 1.0)

    # Apply fractional Kelly for safety and cap at 5% of bankroll per bet
    safe_fraction = min(optimal_fraction * kelly_fraction, 0.05)

    stake = float(bankroll) * safe_fraction

    # Minimum stake (avoid dust bets)
    if stake < 5:
        return 5.0 if stake > 2 else 0.0

    return stake

def should_place_bet(edge: float, model_prob: float, min_edge: float = None, confidence: float = None) -> tuple[bool, str]:
    """
    Determine if bet should be placed based on edge criteria.
    
    Args:
        edge: Expected value edge over market
        model_prob: Model's predicted probability for this outcome
        min_edge: Optional override for minimum edge threshold
        confidence:Optional model confidence score (max probability)
    
    Returns:
        (should_bet, reason)
    """
    if min_edge is None:
        min_edge = RISK_CONFIG['min_edge_threshold']
    
    if edge < min_edge:
        return False, f"Edge too low: {edge:.3f} < {min_edge}"
    
    # Don't bet on extreme probabilities (likely model error)
    min_prob = RISK_CONFIG['min_probability']
    max_prob = RISK_CONFIG['max_probability']
    
    if model_prob < min_prob:
        return False, f"Model probability too low: {model_prob:.3f} < {min_prob}"
    
    if model_prob > max_prob:
        return False, f"Model probability too high: {model_prob:.3f} > {max_prob}"
    
    # ========== NEW: CONFIDENCE FILTER ==========
    # Only bet when model is confident in its prediction
    min_confidence = RISK_CONFIG.get('min_confidence', 0.0)
    if confidence is not None and confidence < min_confidence:
        return False, f"Model confidence too low: {confidence:.3f} < {min_confidence}"
    
    return True, "Sufficient edge and confidence"

async def find_and_place_bets():
    """Find value bets and place them with Kelly Criterion sizing and safety limits."""
    from sqlalchemy.orm import joinedload, contains_eager
    async with AsyncSessionLocal() as session:
        wallet = await get_wallet(session)
        
        # ========== QUICK WIN #5: BANKROLL PROTECTION ==========
        if wallet.balance < (STARTING_BANKROLL * MIN_BANKROLL_THRESHOLD):
            logger.warning(
                f"🛑 BANKROLL PROTECTION: Betting stopped. "
                f"Balance ${wallet.balance:.2f} below threshold ${STARTING_BANKROLL * MIN_BANKROLL_THRESHOLD:.2f}"
            )
            print(f"⚠️ Betting suspended - bankroll below safety threshold")
            return
            
        # ========== QUICK WIN #6: DAILY LOSS LIMIT (NEW PHASE 5) ==========
        # Check today's loss
        from sqlalchemy import func
        from datetime import date, time
        today_start = datetime.combine(date.today(), time.min)
        
        # Calculate daily P&L from DailyStats if available, or calc raw
        # Using raw Bet table for immediate safety
        stmt_daily_pl = select(func.sum(Bet.profit)).where(
            Bet.placed_at >= today_start,
            Bet.status.in_(['WON', 'LOST'])
        )
        res_daily_pl = await session.execute(stmt_daily_pl)
        daily_pl = res_daily_pl.scalar() or 0.0
        
        MAX_DAILY_LOSS = float(wallet.balance) * 0.05 # 5% of CURRENT bankroll
        
        if daily_pl < -MAX_DAILY_LOSS:
             logger.warning(
                f"🛑 DAILY STOP LOSS TRIGGERED: Loss ${abs(daily_pl):.2f} > Limit ${MAX_DAILY_LOSS:.2f}. "
                f"Stopping for the day."
            )
             print(f"🛑 STOPS LOSS TRIGGERED: Daily loss ${abs(daily_pl):.2f}")
             return

        
        # ========== QUICK WIN #4: BET LIMITS ==========
        # Check current pending bets
        stmt_pending = select(Bet).filter(Bet.status == "PENDING")
        res_pending = await session.execute(stmt_pending)
        pending_bets_count = len(res_pending.scalars().all())
        
        if pending_bets_count >= MAX_SIMULTANEOUS_BETS:
            logger.info(
                f"⏸️ BET LIMIT REACHED: {pending_bets_count}/{MAX_SIMULTANEOUS_BETS} pending bets. "
                f"Waiting for settlement before placing new bets."
            )
            print(f"Bet limit reached ({pending_bets_count}/{MAX_SIMULTANEOUS_BETS}). Waiting...")
            return
        
        # 1. Find upcoming matches (LIVE MODE: Only matches in the future)
        # We join Odds, so we use contains_eager for it.
        # We load teams via joinedload.
        now = datetime.now()
        stmt = select(Match).join(Odds).options(
            contains_eager(Match.odds),
            joinedload(Match.home_team),
            joinedload(Match.away_team)
        ).filter(Match.date > now).order_by(Match.date.asc()) # Closest matches first
        
        result = await session.execute(stmt)
        matches = result.scalars().unique().all() # unique() needed when joining
        
        bets_placed = 0
        bets_rejected = 0
        max_new_bets = MAX_SIMULTANEOUS_BETS - pending_bets_count
        
        logger.info(f"\n{'='*60}")
        logger.info(f"🎲 BETTING ENGINE - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"💰 Bankroll: ${wallet.balance:.2f}")
        logger.info(f"📊 Pending Bets: {pending_bets_count}/{MAX_SIMULTANEOUS_BETS}")
        logger.info(f"🎯 Available Slots: {max_new_bets}")
        logger.info(f"{'='*60}\n")
        
        for m in matches:
            # Stop if we've reached our bet limit
            if bets_placed >= max_new_bets:
                logger.info(f"✋ Reached maximum new bets limit ({max_new_bets}). Stopping.")
                break
            
            # Check if we already bet on this match
            stmt_bet = select(Bet).filter(Bet.match_id == m.id)
            res_bet = await session.execute(stmt_bet)
            existing_bet = res_bet.scalars().first()
            
            if existing_bet:
                continue
                
            # Predict
            odds = m.odds
            if not odds: continue

            # Predict using all available features
            model_probs = predict_proba(
                odds.home_win, odds.draw, odds.away_win,
                # Base features
                home_recent_points=m.home_recent_points, 
                away_recent_points=m.away_recent_points,
                home_goals_scored=m.home_goals_scored, 
                home_goals_conceded=m.home_goals_conceded,
                away_goals_scored=m.away_goals_scored, 
                away_goals_conceded=m.away_goals_conceded,
                home_attack_strength=m.home_attack_strength, 
                away_attack_strength=m.away_attack_strength,
                home_xg=m.home_xg or 0,
                away_xg=m.away_xg or 0,
                # Squad values
                home_squad_value=m.home_squad_value or 300.0,
                away_squad_value=m.away_squad_value or 300.0,
                home_squad_avg_age=m.home_squad_avg_age or 26.5,
                away_squad_avg_age=m.away_squad_avg_age or 26.5,
                # Advanced features
                h2h_home_wins=m.h2h_home_wins,
                h2h_draws=m.h2h_draws,
                h2h_away_wins=m.h2h_away_wins,
                h2h_matches=m.h2h_matches,
                h2h_avg_goals=m.h2h_avg_goals,
                home_home_points=m.home_home_points,
                away_away_points=m.away_away_points,
                home_rest_days=m.home_rest_days,
                away_rest_days=m.away_rest_days,
                home_win_streak=m.home_win_streak,
                home_loss_streak=m.home_loss_streak,
                away_win_streak=m.away_win_streak,
                away_loss_streak=m.away_loss_streak
            )
            
            if not model_probs:
                continue
                
            # FPL Integration (Sync call, blocking but acceptable for Phase 1)
            home_status = get_team_status(m.home_team.name)
            away_status = get_team_status(m.away_team.name)
            
            # Calculate edges for all outcomes
            edge_h = model_probs.get('H', 0) - calculate_implied_prob(odds.home_win)
            edge_d = model_probs.get('D', 0) - calculate_implied_prob(odds.draw)
            edge_a = model_probs.get('A', 0) - calculate_implied_prob(odds.away_win)
            
            best_edge = max(edge_h, edge_d, edge_a)
            selection = 'H' if edge_h == best_edge else ('D' if edge_d == best_edge else 'A')
            model_prob = model_probs.get(selection, 0)
            # Calculate confidence (highest probability from model)
            confidence = max(model_probs.get('H', 0), model_probs.get('D', 0), model_probs.get('A', 0))
            
            # ========== BETTER BET SELECTION: MULTI-FACTOR SCORING ==========
            
            # Prepare data for ValueScorer
            
            # 1. H2H Record
            h2h_record = {
                'wins': m.h2h_home_wins,
                'draws': m.h2h_draws,
                'losses': m.h2h_away_wins,
                'total': m.h2h_matches
            }
            if selection == 'A':
                # Flip for away team perspective
                h2h_record = {
                    'wins': m.h2h_away_wins,
                    'draws': m.h2h_draws,
                    'losses': m.h2h_home_wins,
                    'total': m.h2h_matches
                }
            
            # 2. Recent Points & Streak
            recent_points = m.home_recent_points if selection == 'H' else (m.away_recent_points if selection == 'A' else (m.home_recent_points + m.away_recent_points)//2)
            
            streak_length = 0
            if selection == 'H':
                streak_length = m.home_win_streak
            elif selection == 'A':
                streak_length = m.away_win_streak
            else:
                 # For draw, maybe sum of both having draw streaks? Or low variance?
                 # Simplifying: use average streak of not losing
                 streak_length = 0 
            
            # 3. Market Probability
            selected_odds = odds.home_win if selection == 'H' else (odds.draw if selection == 'D' else odds.away_win)
            market_prob = calculate_implied_prob(selected_odds)
            
            # 4. Probabilities array
            probs_array = np.array([model_probs.get('H', 0), model_probs.get('D', 0), model_probs.get('A', 0)])
            
            # Calculate Score
            score_result = scorer.calculate_value_score(
                model_prob=model_prob,
                market_prob=market_prob,
                probabilities=probs_array,
                recent_points=recent_points,
                streak_length=streak_length,
                h2h_record=h2h_record,
                odds=selected_odds
            )
            
            value_score = score_result['overall_score']
            components = score_result['components']
            
            should_bet = scorer.should_place_bet(value_score, min_threshold=0.45)
            reason = f"Score {value_score:.2f} (Edge: {components['edge']:.2f}, Conf: {components['confidence']:.2f}, Form: {components['consistency']:.2f})"
            
            # ========== QUICK WIN #3: COMPREHENSIVE LOGGING ==========
            match_info = f"{m.home_team.name} vs {m.away_team.name}"
            logger.info(f"\n--- {match_info} ---")
            logger.info(f"Date: {m.date}")
            logger.info(f"Odds: H={odds.home_win:.2f} D={odds.draw:.2f} A={odds.away_win:.2f}")
            logger.info(f"Model Probs: H={model_probs.get('H', 0):.3f} D={model_probs.get('D', 0):.3f} A={model_probs.get('A', 0):.3f}")
            logger.info(f"Edges: H={edge_h:+.3f} D={edge_d:+.3f} A={edge_a:+.3f}")
            logger.info(f"Best: {selection} with edge {best_edge:+.3f}")
            
            # Log Value Score details
            logger.info(f"💎 Value Score: {value_score:.3f} ({score_result['recommendation'].upper()})")
            logger.info(f"   Edge: {components['edge']:.2f} | Conf: {components['confidence']:.2f} | Form: {components['consistency']:.2f} | H2H: {components['h2h']:.2f} | Odds: {components['odds_value']:.2f}")

            if not should_bet:
                logger.info(f"❌ REJECTED: Score too low (<0.45)")
                bets_rejected += 1
                continue
            
            # ========== QUICK WIN #1: HALF KELLY STAKE CALCULATION ==========
            selected_odds = odds.home_win if selection == 'H' else (odds.draw if selection == 'D' else odds.away_win)
            
            # Calculate Kelly stake
            bal_f = float(wallet.balance)
            base_stake = calculate_kelly_stake(best_edge, selected_odds, bal_f, KELLY_FRACTION)
            
            # Apply injury adjustments (from FPL integration)
            stake_multiplier = 1.0
            if selection == 'H':
                if home_status['key_injuries']: 
                    stake_multiplier *= 0.5
                    logger.info(f"⚠️ Home team injuries detected - reducing stake by 50%")
                if away_status['key_injuries']: 
                    stake_multiplier *= 1.2
                    logger.info(f"✅ Away team injuries detected - increasing stake by 20%")
            elif selection == 'A':
                if away_status['key_injuries']: 
                    stake_multiplier *= 0.5
                    logger.info(f"⚠️ Away team injuries detected - reducing stake by 50%")
                if home_status['key_injuries']: 
                    stake_multiplier *= 1.2
                    logger.info(f"✅ Home team injuries detected - increasing stake by 20%")

            stake = base_stake * stake_multiplier
            
            # Final safety checks
            bal_f = float(wallet.balance)
            if stake > bal_f:
                stake = bal_f
                logger.warning(f"⚠️ Stake capped at full bankroll: ${stake:.2f}")
            
            if stake <= 0:
                logger.warning(f"❌ Zero stake calculated - skipping bet")
                bets_rejected += 1
                continue
            
            # Calculate expected value
            expected_value = (model_prob * (selected_odds - 1)) - (1 - model_prob)
            kelly_percentage = (stake / bal_f) * 100
            
            logger.info(f"✅ BET APPROVED:")
            logger.info(f"   Selection: {selection} @ {selected_odds:.2f}")
            logger.info(f"   Stake: ${stake:.2f} ({kelly_percentage:.1f}% of bankroll)")
            logger.info(f"   Edge: {best_edge:+.3f} ({best_edge*100:.1f}%)")
            logger.info(f"   Expected Value: {expected_value:+.3f}")
            logger.info(f"   Kelly Fraction: {KELLY_FRACTION} (Half Kelly)")
            
            new_bet = Bet(
                match_id=m.id,
                bet_type=selection,
                stake=stake,
                odds_taken=selected_odds,
                status="PENDING",
                profit=0.0
            )
            
            from decimal import Decimal, ROUND_HALF_UP
            wallet.balance = Decimal(str(wallet.balance)) - Decimal(str(stake)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            session.add(new_bet)
            bets_placed += 1
        
        await session.commit()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"📊 SESSION SUMMARY:")
        logger.info(f"   Bets Placed: {bets_placed}")
        logger.info(f"   Bets Rejected: {bets_rejected}")
        logger.info(f"   New Bankroll: ${wallet.balance:.2f}")
        logger.info(f"   Total Pending: {pending_bets_count + bets_placed}/{MAX_SIMULTANEOUS_BETS}")
        logger.info(f"{'='*60}\n")
        
        print(f"✅ Placed {bets_placed} new bets. Rejected {bets_rejected} (insufficient edge).")

async def settle_bets():
    """Settle pending bets whose match has a result. Safe to run twice at once: each bet is claimed with a
    conditional update (PENDING -> WON/LOST), and only the caller that wins the claim pays it out."""
    from sqlalchemy.orm import contains_eager
    from .wallet_ops import claim_pending_bet, credit_wallet, owner_for
    async with AsyncSessionLocal() as session:
        # Winnings go back to the wallet that paid the stake: Manual bets to User, everything else to System.
        await get_wallet(session, "System")
        await get_wallet(session, "User")

        # Pending bets where match has result
        # We join Match, so use contains_eager
        stmt = select(Bet).join(Match).options(
            contains_eager(Bet.match)
        ).filter(
            Bet.status == "PENDING",
            Match.full_time_result.isnot(None)
        )
        result = await session.execute(stmt)
        pending_bets = result.scalars().unique().all()

        settled = 0
        total_profit = 0

        for bet in pending_bets:
            won = bet.match.full_time_result == bet.bet_type
            profit = bet.stake * bet.odds_taken - bet.stake if won else -bet.stake
            if not await claim_pending_bet(session, bet.id, "WON" if won else "LOST", profit):
                continue  # another settler already took this bet
            if won and not await credit_wallet(session, owner_for(bet), bet.stake * bet.odds_taken):
                await session.rollback()  # no wallet to pay into: leave the bet pending
                logger.error(f"Bet {bet.id} not settled: wallet {owner_for(bet)} is missing")
                return {"settled": 0, "total_profit": 0}
            total_profit += profit
            settled += 1

        await session.commit()
        print(f"Settled {settled} bets. Total Profit/Loss: {total_profit:.2f}")
        return {"settled": settled, "total_profit": total_profit}

def run_backtest():
    """
    Backtest Strategy:
    1. Cutoff: 2024-08-01 (Start of 24/25 Season)
    2. Train on all data BEFORE cutoff.
    3. Simulate betting on data AFTER cutoff.
    4. Return stats.
    """
    from .ml_model import predict_row
    try:
        from .ml_model import train_model_time_series
    except ImportError:
        return {"error": "Time-series training is not available"}

    cutoff_date = datetime(2024, 8, 1)

    # 1. Train first, so a failed run leaves the ledger untouched
    model, train_size = train_model_time_series(cutoff_date)
    if not model:
        return {"error": "Training failed or no data"}

    session = SyncSessionLocal()

    # 2. Reset Wallet & Bets for a clean backtest.
    # WARNING: This deletes user history. For a demo app, this is fine/expected.
    session.query(Bet).delete()
    wallet = session.query(Wallet).first()
    if not wallet:
        wallet = Wallet(balance=1000.0)
        session.add(wallet)
    else:
        wallet.balance = 1000.0
    session.commit()

    # 3. Simulate
    # Get test matches (date >= cutoff) ordered by date
    test_matches = session.query(Match).join(Odds).filter(Match.date >= cutoff_date).order_by(Match.date).all()
    
    bets_placed = 0
    wins = 0
    losses = 0
    
    for m in test_matches:
        odds = m.odds
        
        # Predict using the TIME-SERIES model (not the global one)
        probs = predict_row(
            model, 
            odds.home_win, odds.draw, odds.away_win, 
            m.home_recent_points, m.away_recent_points,
            m.home_goals_scored, m.home_goals_conceded,
            m.away_goals_scored, m.away_goals_conceded,
            m.home_attack_strength, m.away_attack_strength
        )
        if not probs: continue
        
        # Edge Calculation (Same as live)
        implied_h = calculate_implied_prob(odds.home_win)
        edge_h = probs.get('H', 0) - implied_h
        
        implied_d = calculate_implied_prob(odds.draw)
        edge_d = probs.get('D', 0) - implied_d
        
        implied_a = calculate_implied_prob(odds.away_win)
        edge_a = probs.get('A', 0) - implied_a
        
        best_edge = max(edge_h, edge_d, edge_a)
        
        if best_edge > MIN_CONFIDENCE:
            stake = wallet.balance * STAKE_PERCENT
            if stake < 5: stake = 5
            if stake > wallet.balance: stake = wallet.balance
            if stake <= 0: break
            
            selection = 'H' if edge_h == best_edge else ('D' if edge_d == best_edge else 'A')
            selected_odds = odds.home_win if selection == 'H' else (odds.draw if selection == 'D' else odds.away_win)
            
            # Place & Settle IMMEDIATELY (since we have the result)
            profit = 0
            status = "LOST"
            
            if m.full_time_result == selection:
                status = "WON"
                profit = (stake * selected_odds) - stake
                from decimal import Decimal, ROUND_HALF_UP
                wallet.balance = Decimal(str(wallet.balance)) + Decimal(str(profit)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                wins += 1
            else:
                from decimal import Decimal, ROUND_HALF_UP
                wallet.balance = Decimal(str(wallet.balance)) - Decimal(str(stake)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                profit = -stake
                losses += 1
                
            # Record Bet
            new_bet = Bet(
                match_id=m.id,
                bet_type=selection,
                stake=stake,
                odds_taken=selected_odds,
                status=status,
                profit=profit,
                placed_at=m.date # Simulating placed time
            )
            session.add(new_bet)
            bets_placed += 1
            
    session.commit()
    final_balance = wallet.balance
    session.close()
    
    return {
        "status": "Backtest Complete",
        "train_size": train_size,
        "test_size": len(test_matches),
        "bets_placed": bets_placed,
        "wins": wins,
        "losses": losses,
        "final_balance": final_balance,
        "roi": ((final_balance - 1000) / 1000) * 100
    }
