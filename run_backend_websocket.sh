#!/bin/bash
# Run the Smart Bets backend with WebSocket support

cd "$(dirname "$0")"
python3 -m uvicorn backend.main:socket_app --reload --host 0.0.0.0 --port 8000
