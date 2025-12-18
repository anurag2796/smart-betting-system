from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

# PostgreSQL with asyncpg
# Password has @, must start with %40
DATABASE_URL = "postgresql+asyncpg://postgres:Coloreal%401@localhost:5432/smart_bets"

Base = declarative_base()

# Async Engine
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# Sync Engine for Scripts (Ingestion, ML Training)
# We use a separate sync engine because Pandas/Scikit-Learn are blocking anyway.
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
SYNC_DATABASE_URL = "postgresql://postgres:Coloreal%401@localhost:5432/smart_bets"
sync_engine = create_engine(SYNC_DATABASE_URL)
SyncSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

class Team(Base):
    __tablename__ = "teams"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    # Could add stats here later (e.g., current_form)

class Match(Base):
    __tablename__ = "matches"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, index=True)
    home_team_id = Column(Integer, ForeignKey("teams.id"))
    away_team_id = Column(Integer, ForeignKey("teams.id"))
    home_score = Column(Integer, nullable=True)
    away_score = Column(Integer, nullable=True)
    full_time_result = Column(String, nullable=True) # H, D, A
    
    # Feature Engineering Columns
    home_recent_points = Column(Integer, default=0) # Points in last 5 games
    away_recent_points = Column(Integer, default=0)
    
    # New Advanced Features (Rolling 5 games)
    home_goals_scored = Column(Float, default=0.0)
    away_goals_scored = Column(Float, default=0.0)
    home_goals_conceded = Column(Float, default=0.0)
    home_goals_conceded = Column(Float, default=0.0)
    away_goals_conceded = Column(Float, default=0.0)
    
    # New Phase 2 Features
    home_shots_target = Column(Float, default=0.0)
    away_shots_target = Column(Float, default=0.0)
    home_corners = Column(Float, default=0.0)
    away_corners = Column(Float, default=0.0)
    
    home_attack_strength = Column(Float, default=0.0)
    away_attack_strength = Column(Float, default=0.0)

    # Advanced Metrics (Phase 2)
    home_xg = Column(Float, nullable=True) # Expected Goals
    away_xg = Column(Float, nullable=True)
    home_xt = Column(Float, nullable=True) # Expected Threat
    away_xt = Column(Float, nullable=True)
    home_pi_rating = Column(Float, nullable=True)
    away_pi_rating = Column(Float, nullable=True)
    
    home_team = relationship("Team", foreign_keys=[home_team_id])
    away_team = relationship("Team", foreign_keys=[away_team_id])
    
    odds = relationship("Odds", back_populates="match", uselist=False)

class Odds(Base):
    __tablename__ = "odds"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"))
    bookmaker = Column(String)
    home_win = Column(Float)
    draw = Column(Float)
    away_win = Column(Float)
    updated_at = Column(DateTime, default=datetime.utcnow)
    
    match = relationship("Match", back_populates="odds")

class OddsHistory(Base):
    __tablename__ = "odds_history"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), index=True)
    bookmaker = Column(String)
    home_win = Column(Float)
    draw = Column(Float)
    away_win = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    match = relationship("Match")

class Bet(Base):
    __tablename__ = "bets"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"))
    placed_at = Column(DateTime, default=datetime.utcnow)
    bet_type = Column(String) # 'H', 'D', 'A'
    stake = Column(Float)
    odds_taken = Column(Float)
    status = Column(String, default="PENDING") # PENDING, WON, LOST
    profit = Column(Float, default=0.0)
    
    # CLV Tracking
    closing_odds = Column(Float, nullable=True)
    clv = Column(Float, default=0.0) # (Closing Odds / Taken Odds) - 1 or similar metric
    
    match = relationship("Match")

class Wallet(Base):
    __tablename__ = "wallet"
    id = Column(Integer, primary_key=True, index=True)
    balance = Column(Float, default=1000.0)
    updated_at = Column(DateTime, default=datetime.utcnow)
