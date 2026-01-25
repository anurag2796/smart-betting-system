# Smart Bets - Automated Virtual Betting System


> [!IMPORTANT]
> **VIRTUAL SIMULATION ONLY**: This system places **mock bets** using virtual currency. It does not interact with real betting platforms or real money.

## Quick Start Guide

### Start All Services

**Option 1: Automated Script (Coming Soon)**
```bash
./start_all.sh
```

**Option 2: Manual Start**

1. **Start Backend API:**
```bash
python3 -m uvicorn backend.main:socket_app --reload --host 0.0.0.0 --port 8000
```

2. **Start Frontend Dashboard:**
```bash
cd frontend-react
npm run dev
```

3. **Start Automated Betting Scheduler:**
```bash
python3 run_automated_betting.py
```

### Access Points

- **Dashboard**: http://localhost:3000
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### What's Running

Once all services are started:

✅ **Backend API** - Serves data and handles WebSocket  
✅ **Frontend** - React dashboard showing live odds and bets  
✅ **Automated Scheduler** - Places virtual bets every 6 hours  

### Monitor Logs

```bash
# Scheduler logs
tail -f logs/scheduler.log

# Backend logs (console)
# Check the terminal where uvicorn is running
```

### Stop Services

Press `Ctrl+C` in each terminal window, or:

```bash
pkill -f "uvicorn backend.main"
pkill -f "run_automated_betting"
pkill -f "npm run dev"
```

### Quick Health Check

```bash
curl http://localhost:8000/health
curl http://localhost:8000/stats
curl http://localhost:8000/wallet
```

### Troubleshooting

**Backend won't start:**
```bash
# Check if port 8000 is already in use
lsof -i :8000
# Kill existing process
kill -9 <PID>
```

**Scheduler errors:**
```bash
# Check logs
cat logs/scheduler.log
# Reinstall dependencies
pip3 install -r backend/requirements.txt
```

**Frontend issues:**
```bash
cd frontend-react
rm -rf node_modules package-lock.json
npm install
npm run dev
```

### Configuration

**Betting Settings**: `backend/config/betting_config.yaml`  
**Scheduler Interval**: Edit `run_automated_betting.py` (default: 6 hours)  
**Starting Bankroll**: `betting_config.yaml` → `starting_bankroll`

### Performance Tracking

View dashboard at http://localhost:3000 to see:
- Live odds analysis
- Bet history
- Win rate & ROI
- Bankroll evolution

---

**System Status**: FULLY AUTOMATED ✅  
**Last Updated**: 2024-12-17
