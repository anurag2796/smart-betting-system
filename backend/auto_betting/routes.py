"""Auto-betting routes - refactored for shared data layer"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload
from datetime import datetime, timedelta
import logging

from backend.database import AsyncSessionLocal, Wallet, Match
from backend.auto_betting.prediction_engine import PredictionEngine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/betting", tags=["auto-betting"])

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.post("/auto-run")
async def run_auto_betting(db: AsyncSession = Depends(get_db)):
    """
    Run automated betting engine.
    Uses shared data layer (direct DB access) to avoid internal HTTP timeouts.
    """
    try:
        # 1. Get wallet
        res = await db.execute(select(Wallet).where(Wallet.owner == "User"))
        wallet = res.scalars().first()
        if not wallet:
            wallet = Wallet(balance=1000.0, owner="User")
            db.add(wallet)
            await db.commit()
            await db.refresh(wallet)
        
        logger.info(f"Auto-betting started with bankroll: ${wallet.balance:.2f}")
        
        # 2. Fetch today's matches directly from DB
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        
        stmt = select(Match).options(
            selectinload(Match.home_team),
            selectinload(Match.away_team),
            selectinload(Match.odds)
        ).where(
            Match.date >= today_start,
            Match.date < today_end,
            Match.league_id.isnot(None)
        ).order_by(Match.date.asc())
        
        result = await db.execute(stmt)
        match_models = result.scalars().all()
        
        if not match_models:
           logger.info("No matches found for today")
           return {"success": True, "bets_placed": 0, "message": "No matches found today"}
        
        # 3. Map SQLAlchemy models to dictionaries for PredictionEngine
        matches_data = []
        for m in match_models:
            match_dict = {
                "id": m.id,
                "home_team": m.home_team.name if m.home_team else "Unknown",
                "away_team": m.away_team.name if m.away_team else "Unknown",
                "league_id": m.league_id,
                "odds": {
                    "home": m.odds.home_win if m.odds else None,
                    "draw": m.odds.draw if m.odds else None,
                    "away": m.odds.away_win if m.odds else None
                },
                # Pass all other features from the model
                "home_recent_points": m.home_recent_points,
                "away_recent_points": m.away_recent_points,
                "home_goals_scored": m.home_goals_scored,
                "away_goals_scored": m.away_goals_scored,
                "home_goals_conceded": m.home_goals_conceded,
                "away_goals_conceded": m.away_goals_conceded,
                "home_attack_strength": m.home_attack_strength,
                "away_attack_strength": m.away_attack_strength,
                "home_xg": m.home_xg,
                "away_xg": m.away_xg,
                "home_squad_value": m.home_squad_value,
                "away_squad_value": m.away_squad_value,
                "home_squad_avg_age": m.home_squad_avg_age,
                "away_squad_avg_age": m.away_squad_avg_age,
                "h2h_home_wins": m.h2h_home_wins,
                "h2h_draws": m.h2h_draws,
                "h2h_away_wins": m.h2h_away_wins,
                "h2h_matches": m.h2h_matches,
                "h2h_avg_goals": m.h2h_avg_goals,
                "home_home_points": m.home_home_points,
                "away_away_points": m.away_away_points,
                "home_rest_days": m.home_rest_days,
                "away_rest_days": m.away_rest_days,
                "home_win_streak": m.home_win_streak,
                "home_loss_streak": m.home_loss_streak,
                "away_win_streak": m.away_win_streak,
                "away_loss_streak": m.away_loss_streak,
                # Ratings and momentum (placeholders if not in Match model yet)
                "home_recent_rating": getattr(m, 'home_avg_rating', 6.8),
                "away_recent_rating": getattr(m, 'away_avg_rating', 6.8),
                "home_recent_gk_rating": getattr(m, 'home_gk_rating', 6.5),
                "away_recent_gk_rating": getattr(m, 'away_gk_rating', 6.5),
                "home_recent_top_rating": getattr(m, 'home_top_player_rating', 7.5),
                "away_recent_top_rating": getattr(m, 'away_top_player_rating', 7.5),
                "home_recent_momentum": getattr(m, 'home_momentum_score', 400.0),
                "away_recent_momentum": getattr(m, 'away_momentum_score', 400.0)
            }
            matches_data.append(match_dict)
            
        logger.info(f"Processing {len(matches_data)} matches for predictions")
        
        # 4. Generate predictions
        engine = PredictionEngine()
        recommendations = engine.generate_predictions(matches_data, wallet.balance)
        
        # 5. Place bets
        bets_placed = []
        total_staked = 0.0
        
        for rec in recommendations:
            if wallet.balance < rec['stake']:
                logger.warning(f"Insufficient funds for recommended bet on {rec['home_team']}")
                break

            # One bet per match: running the engine again must not stake the same match a second time
            already = await db.execute(text("SELECT 1 FROM automated_bets WHERE match_id = :mid LIMIT 1"),
                                       {"mid": rec['match_id']})
            if already.first() is not None:
                continue
            
            sql = text("""INSERT INTO automated_bets (match_id, prediction_home, prediction_draw, 
                prediction_away, selected_outcome, confidence, edge, expected_value, kelly_fraction, 
                stake, odds, placed_at, bankroll_before) VALUES (:mid, :ph, :pd, :pa, :sel, :conf,
                :edge, :ev, :kf, :stake, :odds, :at, :bb)""")
            
            await db.execute(sql, {
                'mid': rec['match_id'], 
                'ph': rec['prediction_home'],
                'pd': rec['prediction_draw'], 
                'pa': rec['prediction_away'], 
                'sel': rec['selected_outcome'],
                'conf': rec['confidence'], 
                'edge': rec['edge'], 
                'ev': rec['expected_value'],
                'kf': rec['kelly_fraction'], 
                'stake': rec['stake'], 
                'odds': rec['odds'],
                'at': datetime.now(), 
                'bb': float(wallet.balance)
            })
            
            wallet.balance -= rec['stake']
            total_staked += rec['stake']
            bets_placed.append({
                'match': f"{rec['home_team']} vs {rec['away_team']}",
                'selection': rec['selected_outcome'], 
                'odds': rec['odds'], 
                'stake': rec['stake']
            })
        
        await db.commit()
        logger.info(f"Auto-run complete: Placed {len(bets_placed)} bets, Total staked: ${total_staked:.2f}")
        
        return {
            "success": True, 
            "bets_placed": len(bets_placed), 
            "total_staked": round(total_staked, 2),
            "bankroll_remaining": round(float(wallet.balance), 2), 
            "bets": bets_placed
        }
    except Exception as e:
        logger.error(f"Auto-betting error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/recent-bets")
async def get_recent_bets(limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Get recent automated bets with match details."""
    query = text("""
        SELECT 
            ab.id, ab.match_id, ab.placed_at, ab.settled_at,
            ab.selected_outcome, ab.odds, ab.stake, ab.result, ab.profit,
            ab.confidence, ab.edge, ab.expected_value,
            ab.prediction_home, ab.prediction_draw, ab.prediction_away,
            m.home_team_id, m.away_team_id, m.date as match_date,
            ht.name as home_name, att.name as away_name
        FROM automated_bets ab
        LEFT JOIN matches m ON ab.match_id = m.id
        LEFT JOIN teams ht ON m.home_team_id = ht.id
        LEFT JOIN teams att ON m.away_team_id = att.id
        ORDER BY ab.placed_at DESC
        LIMIT :limit
    """)
    
    result = await db.execute(query, {"limit": limit})
    rows = result.fetchall()
    
    bets = []
    for row in rows:
        bets.append({
            "id": row[0],
            "match": f"{row[18]} vs {row[19]}" if row[18] else f"Match {row[1]}",
            "placed_at": row[2].isoformat() if row[2] else None,
            "settled_at": row[3].isoformat() if row[3] else None,
            "selected_outcome": row[4],
            "odds": float(row[5]) if row[5] else 0,
            "stake": float(row[6]) if row[6] else 0,
            "result": row[7],
            "profit": float(row[8]) if row[8] else 0,
            "confidence": float(row[9]) if row[9] else 0,
            "edge": float(row[10]) if row[10] else 0,
            "expected_value": float(row[11]) if row[11] else 0,
            "prediction_home": float(row[12]) if row[12] else 0,
            "prediction_draw": float(row[13]) if row[13] else 0,
            "prediction_away": float(row[14]) if row[14] else 0,
        })
    
    return bets

@router.get("/daily-report")
async def get_daily_report(date: str = None, db: AsyncSession = Depends(get_db)):
    """Get daily report."""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    
    q = text("""SELECT COUNT(*), SUM(CASE WHEN result='WON' THEN 1 ELSE 0 END),
        SUM(stake), SUM(COALESCE(profit,0)) FROM automated_bets WHERE DATE(placed_at)=:d""")
    result = await db.execute(q, {"d": date})
    row = result.fetchone()
    
    if not row or row[0] == 0:
        return {"date": date, "total_bets": 0}
    
    return {"date": date, "total_bets": row[0], "bets_won": row[1] or 0,
            "total_staked": round(row[2] or 0, 2), "total_profit": round(row[3] or 0, 2)}

@router.post("/settle-bets")
async def settle_bets_endpoint(db: AsyncSession = Depends(get_db)):
    """Settle all completed bets and update wallet."""
    # Find pending bets with completed matches
    query = text("""
        SELECT ab.id, ab.match_id, ab.selected_outcome, ab.stake, ab.odds, ab.bankroll_before,
               m.full_time_result
        FROM automated_bets ab
        JOIN matches m ON ab.match_id = m.id
        WHERE ab.result IS NULL 
          AND m.full_time_result IS NOT NULL
    """)
    
    result = await db.execute(query)
    pending_bets = result.fetchall()
    
    if not pending_bets:
        return {"settled": 0, "message": "No bets to settle"}
    
    settled = 0
    total_profit = 0.0
    total_payout = 0.0  # the stake left the wallet at placement, so only the return goes back in
    
    for bet in pending_bets:
        bet_id, match_id, selection, stake, odds, bankroll_before, ft_result = bet
        
        # Determine result
        if selection == ft_result:
            bet_result = "WON"
            profit = (stake * odds) - stake
        elif ft_result == "VOID":
            bet_result = "VOID"
            profit = 0
        else:
            bet_result = "LOST"
            profit = -stake
        
        # Update bet
        update_sql = text("""
            UPDATE automated_bets 
            SET result = :result, profit = :profit, settled_at = :settled_at,
                bankroll_after = :bankroll_after
            WHERE id = :bet_id
        """)
        
        await db.execute(update_sql, {
            'result': bet_result,
            'profit': profit,
            'settled_at': datetime.now(),
            'bankroll_after': float(bankroll_before) + profit,
            'bet_id': bet_id
        })
        
        settled += 1
        total_profit += profit
        total_payout += stake + profit
    
    # Update wallet
    wallet_res = await db.execute(select(Wallet).where(Wallet.owner == "User"))
    wallet = wallet_res.scalars().first()
    if wallet:
        wallet.balance += total_payout
    
    await db.commit()
    
    return {
        "settled": settled,
        "total_profit": round(total_profit, 2),
        "new_balance": round(float(wallet.balance), 2) if wallet else 0
    }
