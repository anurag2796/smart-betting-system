"""Auto-betting routes - fixed"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from datetime import datetime
import requests
import logging

from backend.database import AsyncSessionLocal, Wallet
from backend.auto_betting.prediction_engine import PredictionEngine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/betting", tags=["auto-betting"])

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.post("/auto-run")
async def run_auto_betting(db: AsyncSession = Depends(get_db)):
    """Run automated betting engine."""
    try:
        res = await db.execute(select(Wallet).where(Wallet.owner == "User"))
        wallet = res.scalars().first()
        if not wallet:
            wallet = Wallet(balance=1000.0, owner="User")
            db.add(wallet)
            await db.commit()
            await db.refresh(wallet)
        
        response = requests.get("http://localhost:8000/matches/today", timeout=10)
        matches = response.json()
        
        if not matches:
           return {"success": True, "bets_placed": 0, "message": "No matches"}
        
        engine = PredictionEngine()
        recommendations = engine.generate_predictions(matches, wallet.balance)
        
        bets_placed = []
        total_staked = 0.0
        
        for rec in recommendations:
            if wallet.balance < rec['stake']:
                break
            
            sql = text("""INSERT INTO automated_bets (match_id, prediction_home, prediction_draw, 
                prediction_away, selected_outcome, confidence, edge, expected_value, kelly_fraction, 
                stake, odds, placed_at, bankroll_before) VALUES (:mid, :ph, :pd, :pa, :sel, :conf,
                :edge, :ev, :kf, :stake, :odds, :at, :bb)""")
            
            await db.execute(sql, {'mid': rec['match_id'], 'ph': rec['prediction_home'],
                'pd': rec['prediction_draw'], 'pa': rec['prediction_away'], 'sel': rec['selected_outcome'],
                'conf': rec['confidence'], 'edge': rec['edge'], 'ev': rec['expected_value'],
                'kf': rec['kelly_fraction'], 'stake': rec['stake'], 'odds': rec['odds'],
                'at': datetime.now(), 'bb': wallet.balance})
            
            wallet.balance -= rec['stake']
            total_staked += rec['stake']
            bets_placed.append({'match': f"{rec['home_team']} vs {rec['away_team']}",
                'selection': rec['selected_outcome'], 'odds': rec['odds'], 'stake': rec['stake']})
        
        await db.commit()
        logger.info(f"Placed {len(bets_placed)} bets, ${total_staked:.2f}")
        
        return {"success": True, "bets_placed": len(bets_placed), "total_staked": round(total_staked, 2),
                "bankroll_remaining": round(wallet.balance, 2), "bets": bets_placed}
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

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
