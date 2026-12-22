from sqlalchemy import Column, Integer, String, Float, Numeric, DateTime, ForeignKey, Boolean
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime, timezone
import os


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp (stored naively on SQLite for compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

# Tests point this at a throwaway file so they never touch the real ledger.
from .paths import DATA_DIR

DB_PATH = os.environ.get("SMART_BETS_DB", os.path.join(DATA_DIR, "smart_bets.db"))

# PostgreSQL with asyncpg (Commented out)
# DATABASE_URL = "postgresql+asyncpg://postgres:Coloreal%401@localhost:5432/smart_bets"

# SQLite with aiosqlite
DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"

Base = declarative_base()

# Async Engine
engine = create_async_engine(DATABASE_URL, echo=False, connect_args={"timeout": 30})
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
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
# SYNC_DATABASE_URL = "postgresql://postgres:Coloreal%401@localhost:5432/smart_bets"
SYNC_DATABASE_URL = f"sqlite:///{DB_PATH}"
sync_engine = create_engine(SYNC_DATABASE_URL, connect_args={"timeout": 30})
SyncSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

class Team(Base):
    __tablename__ = "teams"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    # Could add stats here later (e.g., current_form)

class Stadium(Base):
    __tablename__ = "stadiums"
    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id"), unique=True)
    name = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    avg_temperature = Column(Float, nullable=True)  # Annual average in °C
    timezone = Column(String, nullable=True)  # e.g., "Europe/London"
    city = Column(String, nullable=True)
    
    team = relationship("Team")

class Match(Base):
    __tablename__ = "matches"
    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, index=True, nullable=True) # 39=PL, 140=LaLiga, etc.
    date = Column(DateTime, index=True)
    home_team_id = Column(Integer, ForeignKey("teams.id"))
    away_team_id = Column(Integer, ForeignKey("teams.id"))
    home_score = Column(Integer, nullable=True)
    away_score = Column(Integer, nullable=True)
    full_time_result = Column(String, nullable=True) # H, D, A
    referee = Column(String, nullable=True) # Referee Name
    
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
    
    # Squad Values (Phase 2 - Player Features)
    home_squad_value = Column(Float, nullable=True)  # Market value in millions EUR
    away_squad_value = Column(Float, nullable=True)
    home_squad_avg_age = Column(Float, nullable=True)  # Average squad age
    away_squad_avg_age = Column(Float, nullable=True)
    
    # Advanced Features (Phase 2.1 - From Historical Data)
    # Head-to-head
    h2h_home_wins = Column(Integer, default=0)  # Home team H2H wins (last 5 years)
    h2h_draws = Column(Integer, default=0)
    h2h_away_wins = Column(Integer, default=0)
    h2h_matches = Column(Integer, default=0)
    h2h_avg_goals = Column(Float, default=0.0)
    
    # Venue-specific form (last 3 games)
    home_home_points = Column(Integer, default=0)  # Home team at home
    away_away_points = Column(Integer, default=0)  # Away team away
    
    # Rest days
    home_rest_days = Column(Integer, default=7)
    away_rest_days = Column(Integer, default=7)
    
    # Streaks
    home_win_streak = Column(Integer, default=0)
    home_loss_streak = Column(Integer, default=0)
    away_win_streak = Column(Integer, default=0)
    away_loss_streak = Column(Integer, default=0)
    
    home_xt = Column(Float, nullable=True) # Expected Threat
    away_xt = Column(Float, nullable=True)
    home_pi_rating = Column(Float, nullable=True)
    away_pi_rating = Column(Float, nullable=True)

    # Phase 3.1: Player Ratings
    home_avg_rating = Column(Float, nullable=True)
    away_avg_rating = Column(Float, nullable=True)
    home_top_player_rating = Column(Float, nullable=True)
    away_top_player_rating = Column(Float, nullable=True)
    home_gk_rating = Column(Float, nullable=True)
    away_gk_rating = Column(Float, nullable=True)
    
    # Phase 3.2: Advanced Metrics (Momentum/xT)
    home_momentum_score = Column(Float, nullable=True)
    away_momentum_score = Column(Float, nullable=True)
    
    # Phase 4: Environmental & Contextual Features
    # Weather
    match_temperature = Column(Float, nullable=True)  # Celsius
    match_precipitation = Column(Float, nullable=True)  # mm
    match_wind_speed = Column(Float, nullable=True)  # km/h
    
    # Travel & Climate
    travel_distance = Column(Float, nullable=True)  # km
    climate_shock = Column(Float, nullable=True)  # temp difference in °C
    timezone_diff = Column(Integer, nullable=True)  # hours
    
    # Match Context
    is_derby = Column(Boolean, default=False)
    match_importance = Column(Float, nullable=True)  # 1-10 scale
    
    # Referee Stats
    referee_avg_cards = Column(Float, nullable=True)
    referee_home_bias = Column(Float, nullable=True)
    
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
    updated_at = Column(DateTime, default=utcnow)
    
    match = relationship("Match", back_populates="odds")


class Wallet(Base):
    __tablename__ = "wallets"
    id = Column(Integer, primary_key=True, index=True)
    balance = Column(Numeric(12, 2), default=10000.00)
    owner = Column(String, unique=True, default="User")

class OddsHistory(Base):
    __tablename__ = "odds_history"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), index=True)
    bookmaker = Column(String)
    home_win = Column(Float)
    draw = Column(Float)
    away_win = Column(Float)
    timestamp = Column(DateTime, default=utcnow)
    
    match = relationship("Match")

class Bet(Base):
    __tablename__ = "bets"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"))
    placed_at = Column(DateTime, default=utcnow)
    bet_type = Column(String) # 'H', 'D', 'A'
    stake = Column(Float)
    odds_taken = Column(Float)
    status = Column(String, default="PENDING") # PENDING, WON, LOST
    profit = Column(Float, default=0.0)
    source = Column(String, default="System") # 'System' or 'Manual'
    settled_at = Column(DateTime, nullable=True)
    
    # CLV Tracking
    closing_odds = Column(Float, nullable=True)
    clv = Column(Float, default=0.0) # (Closing Odds / Taken Odds) - 1 or similar metric
    
    match = relationship("Match")

class ModelVersion(Base):
    __tablename__ = "model_versions"
    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=utcnow)
    model_type = Column(String) # e.g. "xgb_pl_specialist"
    hyperparameters = Column(String) # JSON string
    training_dataset_size = Column(Integer)
    validation_log_loss = Column(Float)
    
    feature_importances = relationship("FeatureImportance", back_populates="model_version")

class FeatureImportance(Base):
    __tablename__ = "feature_importance"
    id = Column(Integer, primary_key=True, index=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id"))
    feature_name = Column(String)
    importance_score = Column(Float)
    
    model_version = relationship("ModelVersion", back_populates="feature_importances")

class DailyStats(Base):
    __tablename__ = "daily_stats"
    date = Column(DateTime, primary_key=True) # Midnight timestamp
    total_bets = Column(Integer, default=0)
    daily_profit = Column(Float, default=0.0)
    bankroll = Column(Float, default=0.0)
    roi = Column(Float, default=0.0)


class AutomatedBet(Base):
    """Bets from the older auto-betting engine (backend/auto_betting), which queries this table with raw SQL."""
    __tablename__ = "automated_bets"
    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), index=True)
    prediction_home = Column(Float)
    prediction_draw = Column(Float)
    prediction_away = Column(Float)
    selected_outcome = Column(String)
    confidence = Column(Float)
    edge = Column(Float)
    expected_value = Column(Float)
    kelly_fraction = Column(Float)
    stake = Column(Float)
    odds = Column(Float)
    placed_at = Column(DateTime, default=utcnow)
    settled_at = Column(DateTime, nullable=True)
    result = Column(String, nullable=True)
    profit = Column(Float, nullable=True)
    bankroll_before = Column(Float)
    bankroll_after = Column(Float, nullable=True)


class RiskControl(Base):
    """Persistent risk controls and emergency kill-switch (strictly paper-only)."""
    __tablename__ = "risk_controls"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, default="default")
    paper_only = Column(Boolean, default=True, nullable=False)
    kill_switch_engaged = Column(Boolean, default=False, nullable=False)
    daily_loss_cap = Column(Numeric(12, 2), default=250.00, nullable=False)
    max_drawdown_pct = Column(Float, default=0.20, nullable=False)
    peak_bankroll = Column(Numeric(12, 2), default=10000.00, nullable=False)
    negative_clv_enabled = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
