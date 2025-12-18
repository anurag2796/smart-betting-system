from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from .database import AsyncSessionLocal, Wallet, Bet, Match, Team, Odds, OddsHistory
from contextlib import asynccontextmanager
from .database import init_db
import os
import asyncio
import logging

# WebSocket imports
from .websocket import sio, broadcast_odds_update, broadcast_wallet_update

logger = logging.getLogger(__name__)

# Background task for streaming odds
streaming_task = None

async def stream_live_odds():
    """Background task to stream odds updates every 2 seconds"""
    while True:
        try:
            await asyncio.sleep(2)  # Stream every 2 seconds
            
            # Fetch latest odds
            async with AsyncSessionLocal() as db:
                from sqlalchemy.orm import selectinload
                from datetime import datetime, timedelta
                
                cutoff = datetime.utcnow() - timedelta(days=7)
                stmt = select(Match).options(
                    selectinload(Match.home_team),
                    selectinload(Match.away_team),
                    selectinload(Match.odds)
                ).filter(Match.date >= cutoff).order_by(Match.date.desc()).limit(10)
                
                result = await db.execute(stmt)
                matches = result.scalars().all()
                
                odds_data = []
                for m in matches:
                    if not m.odds:
                        continue
                    
                    home_name = m.home_team.name if m.home_team else "Unknown"
                    away_name = m.away_team.name if m.away_team else "Unknown"
                    
                    # Simple mock probabilities (in production, use ML model)
                    import random
                    home_prob = random.uniform(0.25, 0.65)
                    draw_prob = random.uniform(0.2, 0.35)
                    away_prob = 1 - home_prob - draw_prob
                    
                    ev_h = (home_prob * m.odds.home_win) - 1
                    
                    odds_data.append({
                        'match': f"{home_name} vs {away_name}",
                        'match_id': m.id,
                        'home_odds': m.odds.home_win,
                        'draw_odds': m.odds.draw,
                        'away_odds': m.odds.away_win,
                        'edge': ev_h,
                        'recommendation': f"BET HOME ({home_name})" if ev_h > 0.1 else "NO BET"
                    })
                
                # Broadcast to all connected clients
                if odds_data:
                    await broadcast_odds_update(odds_data)
                    logger.debug(f"Streamed {len(odds_data)} matches")
                    
        except Exception as e:
            logger.error(f"Error in odds streaming: {e}")
            await asyncio.sleep(5)  # Wait longer on error

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    
    # Start background odds streaming task
    global streaming_task
    streaming_task = asyncio.create_task(stream_live_odds())
    logger.info("Started live odds streaming task")
    
    yield
    
    # Shutdown
    if streaming_task:
        streaming_task.cancel()
        try:
            await streaming_task
        except asyncio.CancelledError:
            logger.info("Odds streaming task cancelled")



app = FastAPI(title="Smart Bets API - Modernized", version="2.0.0", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Integrate Socket.IO with FastAPI
import socketio
socket_app = socketio.ASGIApp(sio, app)

# Serve Frontend
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")
    
    @app.get("/app")
    async def read_index():
        return FileResponse(os.path.join(frontend_path, "index.html"))


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@app.get("/")
def read_root():
    return {"message": "Smart Bets API v2.0 - Event-Driven Architecture", "status": "operational"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "architecture": "microservices"}

@app.get("/wallet")
async def get_wallet_info(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Wallet))
    wallet = result.scalars().first()
    if not wallet:
        return {"balance": 0}
    return {"balance": wallet.balance, "updated_at": wallet.updated_at}

@app.get("/odds-history/{match_id}")
async def get_odds_history(match_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(OddsHistory)
        .where(OddsHistory.match_id == match_id)
        .order_by(OddsHistory.timestamp.asc())
    )
    history = result.scalars().all()
    return [{
        "timestamp": h.timestamp, 
        "home_win": h.home_win, 
        "draw": h.draw, 
        "away_win": h.away_win
    } for h in history]

@app.get("/bets")
async def get_bets(limit: int = 50, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    stmt = select(Bet).options(
        selectinload(Bet.match).selectinload(Match.home_team),
        selectinload(Bet.match).selectinload(Match.away_team)
    ).order_by(Bet.id.desc()).limit(limit)
    
    result = await db.execute(stmt)
    bets = result.scalars().all()

    data = []
    for b in bets:
        home_name = b.match.home_team.name if b.match.home_team else "Unknown"
        away_name = b.match.away_team.name if b.match.away_team else "Unknown"
        match_info = f"{home_name} vs {away_name}"
        data.append({
            "id": b.id,
            "match": match_info,
            "type": b.bet_type,
            "stake": b.stake,
            "odds": b.odds_taken,
            "status": b.status,
            "profit": b.profit,
            "clv": b.clv,
            "date": b.match.date
        })
    return data

@app.get("/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    total_bets = await db.scalar(select(func.count(Bet.id)))
    wins = await db.scalar(select(func.count(Bet.id)).where(Bet.status == "WON"))
    losses = await db.scalar(select(func.count(Bet.id)).where(Bet.status == "LOST"))
    
    # CLV Stats
    avg_clv = await db.scalar(select(func.avg(Bet.clv)).where(Bet.clv.isnot(None)))
    
    total_bets = total_bets or 0
    wins = wins or 0
    losses = losses or 0
    avg_clv = avg_clv or 0
    
    return {
        "total_bets": total_bets,
        "wins": wins,
        "losses": losses,
        "win_rate": (wins / total_bets) if total_bets > 0 else 0,
        "avg_clv": float(avg_clv)
    }

@app.get("/matches")
async def get_matches(db: AsyncSession = Depends(get_db)):
    """Get recent matches for display"""
    from sqlalchemy.orm import selectinload
    
    stmt = select(Match).options(
        selectinload(Match.home_team),
        selectinload(Match.away_team),
        selectinload(Match.odds)
    ).order_by(Match.date.desc()).limit(20)
    
    result = await db.execute(stmt)
    matches = result.scalars().all()
    
    data = []
    for m in matches:
        home_name = m.home_team.name if m.home_team else "Unknown"
        away_name = m.away_team.name if m.away_team else "Unknown"
        
        odds_data = None
        if m.odds:
            odds_data = {
                "home": m.odds.home_win,
                "draw": m.odds.draw,
                "away": m.odds.away_win
            }
        
        data.append({
            "id": m.id,
            "home_team": home_name,
            "away_team": away_name,
            "date": m.date,
            "result": m.full_time_result,
            "odds": odds_data
        })
    
    return data

@app.get("/live-odds")
async def get_live_odds(db: AsyncSession = Depends(get_db)):
    """Mock live odds endpoint for frontend - returns recent upcoming matches"""
    from sqlalchemy.orm import selectinload
    from datetime import datetime, timedelta
    
    # Get matches from the last 7 days or future matches
    cutoff = datetime.utcnow() - timedelta(days=7)
    
    stmt = select(Match).options(
        selectinload(Match.home_team),
        selectinload(Match.away_team),
        selectinload(Match.odds)
    ).filter(Match.date >= cutoff).order_by(Match.date.desc()).limit(10)
    
    result = await db.execute(stmt)
    matches = result.scalars().all()
    
    analyzed_matches = []
    for m in matches:
        if not m.odds:
            continue
            
        home_name = m.home_team.name if m.home_team else "Unknown"
        away_name = m.away_team.name if m.away_team else "Unknown"
        
        # Simple mock probabilities for demo (in production, use XGBoost)
        import random
        home_prob = random.uniform(0.25, 0.65)
        draw_prob = random.uniform(0.2, 0.35)
        away_prob = 1 - home_prob - draw_prob
        
        ev_h = (home_prob * m.odds.home_win) - 1
        ev_a = (away_prob * m.odds.away_win) - 1
        
        recommendation = "NO BET"
        if ev_h > 0.1:
            recommendation = f"BET HOME ({home_name})"
        elif ev_a > 0.1:
            recommendation = f"BET AWAY ({away_name})"
        
        analyzed_matches.append({
            "match": f"{home_name} vs {away_name}",
            "match_id": m.id,
            "odds": f"{m.odds.home_win:.2f} | {m.odds.draw:.2f} | {m.odds.away_win:.2f}",
            "ai_prob": f"{home_prob:.2f} | {draw_prob:.2f} | {away_prob:.2f}",
            "ev": f"H:{ev_h:.2f} A:{ev_a:.2f}",
            "recommendation": recommendation
        })
    
    return analyzed_matches

@app.post("/train")
async def trigger_training():
    """Trigger model retraining manually"""
    from .ml_model import train_model
    import asyncio
    
    try:
        loop = asyncio.get_running_loop()
        model = await loop.run_in_executor(None, train_model)
        return {"status": "Training complete", "model": "XGBoost"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
