# Smart Bets Trading Terminal - Quick Start Guide

## Current Status ✅

The frontend has been successfully modernized to a professional React-based trading terminal with:
- ✅ Real-time WebSocket streaming
- ✅ Flash-animated odds cells (green/red)
- ✅ Financial-grade charts (Lightweight Charts)
- ✅ Latency monitoring (<100ms typical)
- ✅ Professional bet slip with one-click mode
- ✅ Emergency kill switch
- ✅ Bloomberg Terminal-style dark theme

## Running the Application

### Option 1: Quick Start (Both Servers)

**Terminal 1 - Backend:**
```bash
cd /Users/anurag/codebase/ml/smart_bets
./run_backend_websocket.sh
```

**Terminal 2 - Frontend:**
```bash
cd /Users/anurag/codebase/ml/smart_bets/frontend-react
npm run dev
```

Then open: **http://localhost:5173**

### Option 2: Manual Start

**Backend with WebSocket:**
```bash
cd /Users/anurag/codebase/ml/smart_bets
python3 -m uvicorn backend.main:socket_app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd /Users/anurag/codebase/ml/smart_bets/frontend-react
npm run dev
```

## Important Notes

### WebSocket Connection
⚠️ **Critical:** The backend must run using `socket_app` (not `app`) for WebSocket to work:
- ✅ Correct: `uvicorn backend.main:socket_app`  
- ❌ Wrong: `uvicorn backend.main:app`

### Ports
- Backend: http://localhost:8000
- Frontend: http://localhost:5173
- Old Frontend: http://localhost:8000/app (still accessible)

### First-Time Setup
If you haven't installed frontend dependencies:
```bash
cd frontend-react
npm install
```

## Testing WebSocket Connection

1. Open http://localhost:5173
2. Open browser console (F12)
3. Look for: "WebSocket connected"
4. Check latency indicator in navbar (should show <100ms)
5. Live odds should update every 2 seconds

## Verifying Flash Animations

The flash animations will trigger when:
- Odds values change (simulated with random variations)
- **Green flash** = Odds increased (drift)
- **Red flash** = Odds decreased (shorten)
- Duration: 500ms

To see them in action:
1. Watch the market table for 10-20 seconds
2. When odds update, cells will flash green/red
3. Arrows (↑ ↓) appear during changes

## Troubleshooting

### WebSocket Not Connecting
**Problem:** Latency shows "Disconnected"  
**Solution:** Ensure backend is running with `socket_app`:
```bash
# Stop current backend (Ctrl+C)
./run_backend_websocket.sh
```

### No Data in Market Table
**Problem:** Table shows "Waiting for market data..."  
**Solution:** 
1. Check backend isrunning and database has matches
2. Check browser console for errors
3. Backend should log: "Streamed X matches" every 2 seconds

### Frontend Won't Start
**Problem:** `npm run dev` fails  
**Solution:**
```bash
cd frontend-react
rm -rf node_modules package-lock.json
npm install
npm run dev
```

## Project Structure

```
smart_bets/
├── backend/                    # Python FastAPI backend
│   ├── main.py                # FastAPI + WebSocket server
│   ├── websocket.py           # Socket.IO handlers
│   ├── database.py            # SQLAlchemy models
│   └── ...
├── frontend/                   # OLD vanilla HTML (deprecated)
├── frontend-react/            # NEW React trading terminal ✨
│   ├── src/
│   │   ├── components/        # UI components
│   │   ├── pages/            # Dashboard page
│   │   ├── hooks/            # WebSocket & data hooks
│   │   ├── context/          # Global state
│   │   └── services/         # API client
│   └── package.json
└── run_backend_websocket.sh   # Convenience script

```

## Next Steps

See [walkthrough.md](file:///Users/anurag/.gemini/antigravity/brain/422ea28b-650d-4892-a4a6-09da6e147fec/walkthrough.md) for:
- Complete feature documentation
- Architecture details
- Production deployment guide
- Optional enhancements

## Quick Commands

```bash
# Backend with WebSocket
./run_backend_websocket.sh

# Frontend dev server
cd frontend-react && npm run dev

# Install new frontend deps
cd frontend-react && npm install <package>

# Build production frontend
cd frontend-react && npm run build

# Check backend health
curl http://localhost:8000/health
```

---

**Status:** Ready for testing and development ✅  
**WebSocket:** Enabled ✅  
**Flash Animations:** Active ✅  
**Professional UI:** Complete ✅
