"""
WebSocket handler for real-time data streaming
Provides live odds updates, wallet changes, and bet confirmations
"""
import socketio

from .origins import ALLOWED_ORIGINS
import asyncio
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

# Create Socket.IO server
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins=ALLOWED_ORIGINS,
    logger=True,
    engineio_logger=True
)

# Store active connections
active_connections: Dict[str, Any] = {}


@sio.event
async def connect(sid, environ):
    """Handle client connection"""
    logger.info(f"Client {sid} connected")
    active_connections[sid] = {
        'subscriptions': [],
        'connected_at': asyncio.get_event_loop().time()
    }
    await sio.emit('connected', {'status': 'success', 'sid': sid}, room=sid)


@sio.event
async def disconnect(sid):
    """Handle client disconnection"""
    logger.info(f"Client {sid} disconnected")
    if sid in active_connections:
        del active_connections[sid]


@sio.event
async def ping(sid):
    """Handle ping from client for latency monitoring"""
    await sio.emit('pong', room=sid)


@sio.event
async def subscribe_odds(sid, data):
    """Subscribe client to live odds updates"""
    logger.info(f"Client {sid} subscribed to odds stream")
    
    if sid in active_connections:
        active_connections[sid]['subscriptions'].append('live_odds')
    
    await sio.enter_room(sid, 'live_odds')
    await sio.emit('subscribed', {'stream': 'live_odds', 'status': 'success'}, room=sid)


@sio.event
async def subscribe_wallet(sid, data):
    """Subscribe client to wallet updates"""
    logger.info(f"Client {sid} subscribed to wallet stream")
    
    if sid in active_connections:
        active_connections[sid]['subscriptions'].append('wallet')
    
    await sio.enter_room(sid, 'wallet_updates')
    await sio.emit('subscribed', {'stream': 'wallet', 'status': 'success'}, room=sid)


async def broadcast_odds_update(odds_data: list):
    """Broadcast odds update to all subscribed clients"""
    try:
        await sio.emit('odds_update', odds_data, room='live_odds')
        logger.debug(f"Broadcasted odds update to live_odds room")
    except Exception as e:
        logger.error(f"Error broadcasting odds: {e}")


async def broadcast_wallet_update(wallet_data: dict):
    """Broadcast wallet update to all subscribed clients"""
    try:
        await sio.emit('wallet_update', wallet_data, room='wallet_updates')
        logger.debug(f"Broadcasted wallet update")
    except Exception as e:
        logger.error(f"Error broadcasting wallet: {e}")


async def send_bet_confirmation(sid: str, bet_data: dict):
    """Send bet placement confirmation to specific client"""
    try:
        await sio.emit('bet_placed', bet_data, room=sid)
        logger.info(f"Sent bet confirmation to {sid}")
    except Exception as e:
        logger.error(f"Error sending bet confirmation: {e}")


async def broadcast_market_alert(alert_data: dict):
    """Broadcast market anomaly alerts to all clients"""
    try:
        await sio.emit('market_alert', alert_data, room='live_odds')
        logger.warning(f"Broadcasted market alert: {alert_data}")
    except Exception as e:
        logger.error(f"Error broadcasting alert: {e}")


def get_active_connections_count():
    """Get count of active WebSocket connections"""
    return len(active_connections)
