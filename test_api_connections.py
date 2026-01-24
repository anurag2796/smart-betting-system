"""
Test API Connections for Multi-League Ingestion

This script tests the API-Football and Odds API connections
to ensure they're working before running full ingestion.
"""

import asyncio
import httpx
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load API keys from environment
API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
ODDS_API_KEY = os.getenv('ODDS_API_KEY')

# Try loading from .env if not found
if not API_FOOTBALL_KEY or not ODDS_API_KEY:
    try:
        from dotenv import load_dotenv
        load_dotenv()
        API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
        ODDS_API_KEY = os.getenv('ODDS_API_KEY')
    except ImportError:
        pass


async def test_api_football():
    """Test API-Football connection"""
    if not API_FOOTBALL_KEY:
        logger.error("❌ API_FOOTBALL_KEY not set!")
        logger.info("Follow the guide in API_SETUP_GUIDE.md to get your key")
        return False
    
    logger.info("🔍 Testing API-Football connection...")
    
    url = "https://v3.football.api-sports.io/leagues"
    headers = {
        'x-apisports-key': API_FOOTBALL_KEY  # New auth header
    }
    params = {'id': 39}  # Premier League
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()
            
            if data.get('response'):
                league_name = data['response'][0]['league']['name']
                logger.info(f"✅ API-Football connected! Test league: {league_name}")
                return True
            else:
                logger.error(f"❌ Unexpected response: {data}")
                return False
                
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP Error: {e.response.status_code}")
        logger.error(f"Response: {e.response.text}")
        return False
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
        return False


async def test_odds_api():
    """Test The Odds API connection"""
    if not ODDS_API_KEY:
        logger.error("❌ ODDS_API_KEY not set!")
        return False
    
    logger.info("🔍 Testing Odds API connection...")
    
    url = "https://api.the-odds-api.com/v4/sports"
    params = {'apiKey': ODDS_API_KEY}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()
            
            if isinstance(data, list) and len(data) > 0:
                soccer_sports = [s for s in data if 'soccer' in s.get('key', '').lower()]
                logger.info(f"✅ Odds API connected! Found {len(soccer_sports)} soccer leagues")
                logger.info(f"   Sample: {soccer_sports[0]['title'] if soccer_sports else 'N/A'}")
                return True
            else:
                logger.error(f"❌ Unexpected response: {data}")
                return False
                
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP Error: {e.response.status_code}")
        logger.error(f"Response: {e.response.text}")
        return False
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
        return False


async def check_api_quota():
    """Check remaining quota for Odds API"""
    if not ODDS_API_KEY:
        return
    
    logger.info("📊 Checking Odds API quota...")
    
    url = "https://api.the-odds-api.com/v4/sports"
    params = {'apiKey': ODDS_API_KEY}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, timeout=10.0)
            
            # Check rate limit headers
            requests_used = response.headers.get('x-requests-used', 'Unknown')
            requests_remaining = response.headers.get('x-requests-remaining', 'Unknown')
            
            logger.info(f"   Requests used: {requests_used}")
            logger.info(f"   Requests remaining: {requests_remaining}")
            
    except Exception as e:
        logger.warning(f"Could not check quota: {e}")


async def main():
    """Run all API tests"""
    print("\n" + "="*70)
    print("🧪 API CONNECTION TESTS")
    print("="*70 + "\n")
    
    # Test API-Football
    api_football_ok = await test_api_football()
    print()
    
    # Test Odds API
    odds_api_ok = await test_odds_api()
    print()
    
    # Check quota
    if odds_api_ok:
        await check_api_quota()
    
    # Summary
    print("\n" + "="*70)
    print("📋 SUMMARY")
    print("="*70)
    print(f"API-Football: {'✅ Ready' if api_football_ok else '❌ Not configured'}")
    print(f"Odds API:     {'✅ Ready' if odds_api_ok else '❌ Not configured'}")
    
    if api_football_ok and odds_api_ok:
        print("\n🎉 All APIs ready! You can now run multi-league ingestion.")
        print("\nNext steps:")
        print("1. Run: python3 -m backend.multi_league_ingestion")
        print("2. Or use automated scheduler: python3 -m backend.ingestion_scheduler")
    else:
        print("\n⚠️  Some APIs not configured. See API_SETUP_GUIDE.md for setup instructions.")
    
    print("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
