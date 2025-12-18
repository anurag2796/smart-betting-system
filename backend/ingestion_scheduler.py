"""
Simplified match ingestion for scheduler.

This version fetches upcoming matches from the API without 
the full historical backfill.
"""

import asyncio
from datetime import datetime, timedelta
from .database import AsyncSessionLocal, Match, Team, Odds
from sqlalchemy import select
import logging
import httpx

logger = logging.getLogger(__name__)

async def ingest_upcoming_matches():
    """
    Fetch upcoming matches from API (next 7 days).
    
    This is a lightweight version for the scheduler.
    """
    try:
        # For now, this is a placeholder since we don't have live API configured
        logger.info("📡 Checking for new matches...")
        
        # In production, this would call:
        # - The Odds API for upcoming fixtures
        # - API-Football for match details
        # - FPL API for team status
        
        # For demo purposes, we'll just log
        logger.info("ℹ️  Using existing match database (live API not configured)")
        logger.info("ℹ️  To enable: Add API keys to backend/config/api_keys.yaml")
        
        return True
        
    except Exception as e:
        logger.error(f"Error fetching matches: {e}")
        raise
