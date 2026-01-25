"""Auto-betting routes - fixed with recent bets endpoint"""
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
        # 1. Get wallet
        res = await db.execute(select(Wallet).where(Wallet.owner == "User"))
        wallet = res.scalars().first()
        if not wallet:
            wallet = Wallet(balance=1000.0, owner="User")
            db.add(wallet)
            await db.commit()
            await db.refresh(wallet)
        
        logger.info(f"Auto-betting: ${wallet.balance:.2f}")
        
        # 2. Fetch matches with increased timeout
        try:
            response = requests.get("http://localhost:8000/matches/today", timeout=30)
            matches = response.json()
            logger.info(f"Fetched {len(matches)} matches")
        except Exception as e:
            logger.error(f"Match fetch error: {e}")
            return {"success": False, "error": str(e), "bets_placed": 0}
        
        if not matches:
           return {"success": True, "bets_placed": 0, "message": "No matches"}
        
        # 3. Generate predictions
        engine = PredictionEngine()
        recommendations = engine.generate_predictions(matches, wallet.balance)
        logger.info(f"Generated {len(recommendations)} bet recommendations")
        
        # 4. Place bets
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

@router.get("/recent-bets")
async def get_recent_bets(limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Get recent automated bets with match details."""
    query = text("""
        SELECT 
            ab.id, ab.match_id, ab.placed_at, ab.settled_at,
            ab.selected_outcome, ab.odds, ab.stake, ab.result, ab.profit,
            ab.confidence, ab.edge, ab.expected_value,
            ab.prediction_home, ab.prediction_draw, ab.prediction_away,
            m.home_team, m.away_team, m.date as match_date
        FROM automated_bets ab
        LEFT JOIN matches m ON ab.match_id = m.id
        ORDER BY ab.placed_at DESC
        LIMIT :limit
    """)
    
    result = await db.execute(query, {"limit": limit})
    rows = result.fetchall()
    
    bets = []
    for row in rows:
        bets.append({
            "id": row[0],
            "match": f"{row[15]} vs {row[16]}" if row[15] else f"Match {row[1]}",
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
