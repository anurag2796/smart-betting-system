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
            
            # Model predictions for upcoming fixtures (see backend/model_v2)
            from .model_v2.routes import live_rows
            odds_data = live_rows(limit=10)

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

# CORS: only the local dashboard may read responses
from .origins import ALLOWED_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def reject_cross_site_writes(request, call_next):
    """CORS does not stop a plain cross-site POST from running, so refuse writes from other sites here.

    Requests without an Origin header (curl, scripts on this machine) are allowed; the server listens on 127.0.0.1.
    """
    from fastapi.responses import JSONResponse
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in ALLOWED_ORIGINS:
        return JSONResponse({"detail": "origin not allowed"}, status_code=403)
    return await call_next(request)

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

# Model v2: walk-forward model, honest backtest, upcoming predictions
from backend.model_v2.routes import router as model_v2_router
app.include_router(model_v2_router)

# Include auto-betting router
try:
    from backend.auto_betting.routes import router as auto_betting_router
    app.include_router(auto_betting_router)
    logger.info("✅ Auto-betting router included")
except Exception as e:
    logger.error(f"Failed to include auto-betting router: {e}")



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
    try:
        # Default to User wallet
        result = await db.execute(select(Wallet).where(Wallet.owner == "User"))
        wallet = result.scalars().first()
        if not wallet:
             return {"balance": 0.0}
        return {"balance": wallet.balance}
    except Exception as e:
        logger.error(f"Error fetching wallet: {e}")
        raise HTTPException(status_code=500, detail=str(e))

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
async def get_bets(limit: int = 50, source: str = None, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    from .cashout import calculate_cashout_value
    stmt = select(Bet).options(
        selectinload(Bet.match).selectinload(Match.home_team),
        selectinload(Bet.match).selectinload(Match.away_team)
    ).order_by(Bet.id.desc()).limit(limit)
    
    if source:
        stmt = stmt.filter(Bet.source == source)
        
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
            "date": b.match.date,
            "source": b.source or "System",
            "cashout_value": calculate_cashout_value(b.stake, b.odds_taken, b.bet_type, b.match.date) if b.status == 'PENDING' else 0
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
    try:
        pass
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/backtest-results")
async def get_backtest_results():
    """Get model comparison backtest results."""
    import json
    results_path = os.path.join(os.path.dirname(__file__), "data", "backtest_results.json")
    
    if not os.path.exists(results_path):
        raise HTTPException(status_code=404, detail="Backtest results not found. Run the backtest script first.")
    
    try:
        with open(results_path, 'r') as f:
            results = json.load(f)
        return results
    except Exception as e:
        logger.error(f"Error reading backtest results: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats/history")
async def get_stats_history(limit: int = 30, db: AsyncSession = Depends(get_db)):
    """Get daily stats history for charting"""
    from .database import DailyStats
    result = await db.execute(
        select(DailyStats).order_by(DailyStats.date.asc()).limit(limit)
    )
    stats = result.scalars().all()
    return [{
        "date": s.date.strftime("%Y-%m-%d"),
        "profit": s.daily_profit,
        "roi": s.roi,
        "bankroll": s.bankroll,
        "bets": s.total_bets
    } for s in stats]

@app.get("/models/latest")
async def get_latest_model(db: AsyncSession = Depends(get_db)):
    """Get latest model training info"""
    from .database import ModelVersion
    result = await db.execute(
        select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(1)
    )
    model = result.scalars().first()
    if not model:
        return {}
        
    return {
        "id": model.id,
        "created_at": model.created_at,
        "type": model.model_type,
        "log_loss": model.validation_log_loss,
        "training_size": model.training_dataset_size
    }

@app.get("/analytics/features")
async def get_feature_importance(db: AsyncSession = Depends(get_db)):
    """Get feature importance for the latest model"""
    from .database import ModelVersion, FeatureImportance
    
    # Get latest model
    res_model = await db.execute(
        select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(1)
    )
    model = res_model.scalars().first()
    if not model:
        return []
        
    # Get features
    res_features = await db.execute(
        select(FeatureImportance)
        .where(FeatureImportance.model_version_id == model.id)
        .order_by(FeatureImportance.importance_score.desc())
    )
    features = res_features.scalars().all()
    
    return [{
        "name": f.feature_name,
        "score": f.importance_score
    } for f in features]

@app.get("/analytics/roi-rolling")
async def get_rolling_roi(window: int = 10, db: AsyncSession = Depends(get_db)):
    """Calculate rolling ROI over the last N bets"""
    from sqlalchemy.orm import selectinload
    stmt = select(Bet).join(Match).options(selectinload(Bet.match)).filter(Bet.status.in_(['WON', 'LOST'])).order_by(Match.date.asc())
    result = await db.execute(stmt)
    bets = result.scalars().all()
    
    data = []
    points = []
    
    # Simple rolling window
    for i, bet in enumerate(bets):
        # Add to window
        points.append(bet)
        if len(points) > window:
            points.pop(0)
            
        # Calculate stats for current window
        total_stake = sum(b.stake for b in points)
        total_profit = sum(b.profit for b in points)
        
        if total_stake > 0:
            roi = (total_profit / total_stake) * 100
            data.append({
                "bet_id": bet.id,
                "date": bet.match.date.strftime("%Y-%m-%d"),
                "roi": roi
            })
            
    return data

@app.get("/analytics/performance-by-odds")
async def get_performance_by_odds(db: AsyncSession = Depends(get_db)):
    """Group performance by odds buckets"""
    stmt = select(Bet).filter(Bet.status.in_(['WON', 'LOST']))
    result = await db.execute(stmt)
    bets = result.scalars().all()
    
    buckets = {
        "1.0-1.5": {"total": 0, "wins": 0, "profit": 0},
        "1.5-2.0": {"total": 0, "wins": 0, "profit": 0},
        "2.0-3.0": {"total": 0, "wins": 0, "profit": 0},
        "3.0+":    {"total": 0, "wins": 0, "profit": 0},
    }
    
    for b in bets:
        odds = b.odds_taken
        key = "3.0+"
        if odds < 1.5: key = "1.0-1.5"
        elif odds < 2.0: key = "1.5-2.0"
        elif odds < 3.0: key = "2.0-3.0"
        
        buckets[key]["total"] += 1
        buckets[key]["profit"] += b.profit
        if b.status == "WON":
            buckets[key]["wins"] += 1
            
    return [{"range": k, **v} for k, v in buckets.items()]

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

@app.get("/matches/today")
async def get_todays_matches(db: AsyncSession = Depends(get_db)):
    """Get ALL matches for today (Jan 24) with results if available."""
    from datetime import datetime, timedelta
    from sqlalchemy.orm import selectinload
    
    # Get start and end of today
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
    ).order_by(Match.date.asc()).limit(100)
    
    result = await db.execute(stmt)
    matches = result.scalars().all()
    
    data = []
    for m in matches:
        home_name = m.home_team.name if m.home_team else "Unknown"
        away_name = m.away_team.name if m.away_team else "Unknown"
        
        data.append({
            "id": m.id,
            "date": m.date.isoformat(),
            "home_team": home_name,
            "away_team": away_name,
            "league_id": m.league_id,
            "home_score": m.home_score,  # Result if available
            "away_score": m.away_score,  # Result if available
            "odds": {
                "home": m.odds.home_win if m.odds else None,
                "draw": m.odds.draw if m.odds else None,
                "away": m.odds.away_win if m.odds else None
            }
        })
    return data

@app.get("/matches/upcoming")
async def get_upcoming_matches(db: AsyncSession = Depends(get_db)):
    """Get upcoming matches: incomplete matches today + next 3 days (Jan 25-27)."""
    from datetime import datetime, timedelta
    from sqlalchemy.orm import selectinload
    
    # Current time and date boundaries
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    future_end = today_start + timedelta(days=4)  # Today + next 3 days
    
    stmt = select(Match).options(
        selectinload(Match.home_team),
        selectinload(Match.away_team),
        selectinload(Match.odds)
    ).where(
        Match.date >= now,  # Matches from current time onwards (not completed)
        Match.date < future_end,
        Match.league_id.isnot(None)
    ).order_by(Match.date.asc()).limit(100)
    
    result = await db.execute(stmt)
    matches = result.scalars().all()
    
    data = []
    for m in matches:
        home_name = m.home_team.name if m.home_team else "Unknown"
        away_name = m.away_team.name if m.away_team else "Unknown"
        
        data.append({
            "id": m.id,
            "date": m.date.isoformat(),
            "home_team": home_name,
            "away_team": away_name,
            "league_id": m.league_id,
            "odds": {
                "home": m.odds.home_win if m.odds else None,
                "draw": m.odds.draw if m.odds else None,
                "away": m.odds.away_win if m.odds else None
            }
        })
    return data

from typing import Literal, Optional
from pydantic import BaseModel, Field

class ManualBetRequest(BaseModel):
    match_id: int
    selection: Literal["H", "D", "A"]
    stake: float = Field(gt=0, allow_inf_nan=False)
    # Accepted so older clients keep working, but never used: the server prices the bet from its own odds.
    odds: Optional[float] = Field(default=None, gt=1, allow_inf_nan=False)


async def current_odds(db: AsyncSession, match_id: int, selection: str) -> Optional[float]:
    """The server's latest odds for one outcome of a match, or None when there are none to bet on."""
    row = (await db.execute(
        select(Odds).where(Odds.match_id == match_id).order_by(Odds.updated_at.desc(), Odds.id.desc())
    )).scalars().first()
    if row is None:
        return None
    value = {"H": row.home_win, "D": row.draw, "A": row.away_win}[selection]
    return value if value is not None and value > 1 else None

@app.post("/bets/manual")
async def place_manual_bet(bet_req: ManualBetRequest, db: AsyncSession = Depends(get_db)):
    """Place a manual bet"""
    from datetime import datetime
    from sqlalchemy import update

    match = await db.get(Match, bet_req.match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.full_time_result is not None:
        raise HTTPException(status_code=400, detail="Match already has a result")

    # The price comes from our own odds table; whatever number the client sent is ignored.
    odds_taken = await current_odds(db, bet_req.match_id, bet_req.selection)
    if odds_taken is None:
        raise HTTPException(status_code=400, detail="No odds available for this selection")

    # 1. Wallet
    res_wallet = await db.execute(select(Wallet).where(Wallet.owner == "User"))
    wallet = res_wallet.scalars().first()
    
    if not wallet:
        # Create if missing (lazy init for safety)
        wallet = Wallet(balance=10000.0, owner="User")
        db.add(wallet)
        await db.commit() # ensure ID
        await db.refresh(wallet)

    # 2. Take the stake in one statement that checks the balance, so two requests cannot both spend it
    from decimal import Decimal, ROUND_HALF_UP
    stake_dec = Decimal(str(bet_req.stake)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    debit = await db.execute(
        update(Wallet).where(Wallet.id == wallet.id, Wallet.balance >= stake_dec)
        .values(balance=Wallet.balance - stake_dec))
    if debit.rowcount != 1:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Insufficient funds")

    # 3. Place Bet
    new_bet = Bet(
        match_id=bet_req.match_id,
        bet_type=bet_req.selection,
        stake=bet_req.stake,
        odds_taken=odds_taken,
        status="PENDING",
        source="Manual",
        placed_at=datetime.utcnow(),
    )
    db.add(new_bet)
    await db.commit()
    await db.refresh(new_bet)
    new_balance = await db.scalar(select(Wallet.balance).where(Wallet.id == wallet.id))
    
    return {"status": "success", "bet_id": new_bet.id, "odds": odds_taken, "new_balance": new_balance}

@app.post("/bets/{bet_id}/cashout")
async def cashout_bet(bet_id: int, db: AsyncSession = Depends(get_db)):
    """Cashout a bet dynamically.

    The bet is claimed with a conditional update (PENDING -> CASHOUT), so it can be paid only once,
    and nothing changes if the owner's wallet does not exist.
    """
    from sqlalchemy.orm import selectinload
    from .cashout import calculate_cashout_value
    from .wallet_ops import claim_pending_bet, credit_wallet, owner_for

    # 1. Get Bet with Match info
    stmt = select(Bet).options(selectinload(Bet.match)).where(Bet.id == bet_id)
    res = await db.execute(stmt)
    bet = res.scalars().first()

    if not bet:
        raise HTTPException(status_code=404, detail="Bet not found")

    if bet.status != "PENDING":
        raise HTTPException(status_code=400, detail="Bet is already settled or cashed out")
    if bet.match is None:
        raise HTTPException(status_code=404, detail="Match not found")

    # 2. Calculate Value
    value = calculate_cashout_value(bet.stake, bet.odds_taken, bet.bet_type, bet.match.date)

    # 3. Claim the bet, then pay the wallet that staked it (Manual -> User, otherwise System)
    owner = owner_for(bet)
    if not await claim_pending_bet(db, bet.id, "CASHOUT", value - bet.stake):  # net profit, usually negative
        await db.rollback()
        raise HTTPException(status_code=400, detail="Bet is already settled or cashed out")
    if not await credit_wallet(db, owner, value):
        await db.rollback()
        raise HTTPException(status_code=404, detail=f"Wallet not found for {owner}; bet unchanged")
    await db.commit()

    new_balance = await db.scalar(select(Wallet.balance).where(Wallet.owner == owner))
    return {"status": "success", "cashout_value": value, "new_balance": new_balance}

@app.post("/bets/{bet_id}/cancel")
async def cancel_bet(bet_id: int, db: AsyncSession = Depends(get_db)):
    """Cancel a bet before match starts (Full Refund). Refunds once; nothing changes without a wallet."""
    from datetime import datetime
    from .wallet_ops import claim_pending_bet, credit_wallet, owner_for

    bet = await db.get(Bet, bet_id)
    if not bet:
         raise HTTPException(status_code=404, detail="Bet not found")

    if bet.status != "PENDING":
        raise HTTPException(status_code=400, detail="Cannot cancel settled bet")

    # A refund is only for bets on matches that have not started; after that the result decides the bet.
    match = await db.get(Match, bet.match_id)
    if match is not None and (match.full_time_result is not None or match.date <= datetime.utcnow()):
        raise HTTPException(status_code=400, detail="Match has started; the bet can no longer be cancelled")

    # Claim the bet, then refund the wallet that staked it
    owner = owner_for(bet)
    refund = bet.stake
    if not await claim_pending_bet(db, bet.id, "CANCELLED", 0.0):
        await db.rollback()
        raise HTTPException(status_code=400, detail="Cannot cancel settled bet")
    if not await credit_wallet(db, owner, refund):
        await db.rollback()
        raise HTTPException(status_code=404, detail=f"Wallet not found for {owner}; bet unchanged")
    await db.commit()

    new_balance = await db.scalar(select(Wallet.balance).where(Wallet.owner == owner))
    return {"status": "success", "refund": refund, "new_balance": new_balance}

@app.get("/passbook")
async def get_passbook(owner: str = "User", db: AsyncSession = Depends(get_db)):
    """Get betting ledger (Passbook) for a specific owner"""
    from datetime import datetime
    
    # 1. Get Wallet
    res_wallet = await db.execute(select(Wallet).where(Wallet.owner == owner))
    wallet = res_wallet.scalars().first()
    if not wallet:
        return []
        
    # 2. Get All Bets for Owner
    # Map Owner to Source for filtering
    # User -> Manual, System -> System
    source = "Manual" if owner == "User" else "System"
    
    stmt = select(Bet).filter(Bet.source == source).order_by(Bet.placed_at.asc())
    result = await db.execute(stmt)
    bets = result.scalars().all()
    
    ledger = []
    
    
    # Process Bets chronologically
    # We need to interleave Placed (Debit) and Settled (Credit) events
    events = []
    
    for b in bets:
        # Debit Event (Placed)
        events.append({
            "time": b.placed_at,
            "type": "DEBIT",
            "amount": b.stake,
            "description": f"Bet Placed: {b.bet_type} (ID: {b.id})"
        })
        
        # Credit Event (Settled)
        if b.status in ["WON", "CASHOUT", "CANCELLED"]:
            payout = 0
            if b.status == "WON":
                payout = b.stake * b.odds_taken
            elif b.status == "CASHOUT":
                payout = b.stake + b.profit # Profit is net, so Stake + Net = Total Return
            elif b.status == "CANCELLED":
                payout = b.stake
                
            settled_time = b.settled_at
            if not settled_time:
                # Fallback for old bets: match date + 2 hours
                # Or just placed_at + 2 hours if match not loaded options
                # Let's assume match date is available if eager loaded, else heuristic
                settled_time = b.placed_at # Weak fallback
            
            events.append({
                "time": settled_time,
                "type": "CREDIT",
                "amount": payout,
                "description": f"Bet Settled: {b.status} (ID: {b.id})"
            })

    # The auto-betting engine (backend/auto_betting) also stakes from and pays into the User wallet,
    # but keeps its bets in automated_bets. Without them the opening deposit below would absorb its money.
    if owner == "User":
        from .database import AutomatedBet
        for ab in (await db.execute(select(AutomatedBet).order_by(AutomatedBet.placed_at.asc()))).scalars():
            events.append({"time": ab.placed_at, "type": "DEBIT", "amount": ab.stake,
                           "description": f"Auto Bet Placed: {ab.selected_outcome} (Auto ID: {ab.id})"})
            if ab.result in ("WON", "VOID") and ab.profit is not None:
                events.append({"time": ab.settled_at or ab.placed_at, "type": "CREDIT",
                               "amount": ab.stake + ab.profit,
                               "description": f"Auto Bet Settled: {ab.result} (Auto ID: {ab.id})"})

    # Sort by time
    events.sort(key=lambda x: x["time"])

    # Opening deposit: whatever makes the replayed events end at the wallet's balance
    running_balance = float(wallet.balance) + sum(e["amount"] for e in events if e["type"] == "DEBIT") \
        - sum(e["amount"] for e in events if e["type"] == "CREDIT")
    ledger.append({
        "date": (events[0]["time"].isoformat() if events else datetime.utcnow().isoformat()),
        "description": "Initial Deposit",
        "debit": 0,
        "credit": round(running_balance, 2),
        "balance": round(running_balance, 2)
    })
    
    # Build Ledger (amounts are money: show whole cents)
    for e in events:
        amount = round(e["amount"], 2)
        if e["type"] == "DEBIT":
            running_balance = round(running_balance - amount, 2)
            ledger.append({
                "date": e["time"].isoformat(),
                "description": e["description"],
                "debit": amount,
                "credit": 0,
                "balance": running_balance
            })
        else:
            running_balance = round(running_balance + amount, 2)
            ledger.append({
                "date": e["time"].isoformat(),
                "description": e["description"],
                "debit": 0,
                "credit": amount,
                "balance": running_balance
            })
            
    return ledger.reverse() or ledger # Show newest first

@app.get("/live-odds")
async def get_live_odds():
    """Upcoming fixtures with model probabilities and any virtual value bet."""
    from .model_v2.routes import live_rows
    return live_rows()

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

@app.post("/api/model/retrain")
async def trigger_auto_retrain():
    """
    Trigger automated model retraining (runs auto_retrain.py script).
    Returns immediately and executes in background.
    """
    import functools
    import subprocess
    import sys
    import asyncio
    
    try:
        # Run auto_retrain.py in background
        script_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "scripts", "maintenance", "auto_retrain.py"
        )
        
        # Execute in background
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            functools.partial(subprocess.run, [sys.executable, script_path],
                              cwd=os.path.dirname(os.path.dirname(__file__)))
        )
        
        return {
            "status": "success",
            "message": "Model retraining triggered successfully"
        }
    except Exception as e:
        logger.error(f"Failed to trigger retraining: {e}")
        raise HTTPException(status_code=500, detail=str(e))

