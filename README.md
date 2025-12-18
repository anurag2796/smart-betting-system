# Smart Football Betting System

An automated machine learning system for football (soccer) match prediction and virtual betting. Uses XGBoost for predictions, Kelly Criterion for bet sizing, and real-time odds tracking.

## Features

- **ML-Powered Predictions**: XGBoost model trained on 16,000+ Premier League matches
- **Automated Betting**: Runs every 6 hours, evaluating matches and placing virtual bets
- **Smart Filters**: Only bets when model has 2%+ edge and 55%+ confidence
- **Kelly Criterion**: Optimal bet sizing based on perceived edge
- **Real-Time Dashboard**: React frontend showing live odds, bet history, and performance
- **Bankroll Protection**: Stops betting if balance drops below threshold

## Quick Start

### Prerequisites
- Python 3.12+
- Node.js 16+ (for frontend)
- SQLite

### Installation

```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/smart-betting-system.git
cd smart-betting-system

# Install Python dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Install frontend dependencies
cd frontend-react
npm install
cd ..
```

### Running the System

```bash
# Terminal 1: Start backend API
python3 -m uvicorn backend.main:socket_app --reload --port 8000

# Terminal 2: Start frontend
cd frontend-react && npm run dev

# Terminal 3: Start automated betting
python3 run_betting.py
```

Access the dashboard at http://localhost:5173

## Architecture

```
smart_bets/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── betting_engine.py    # Bet placement logic
│   ├── ml_model.py          # XGBoost training/prediction
│   ├── database.py          # SQLAlchemy models
│   └── config/
│       └── betting_config.yaml  # Filters, thresholds
├── frontend-react/          # React dashboard
├── run_betting.py           # Automated betting scheduler
└── train_pl_specialist.py   # Model training script
```

## Performance

**Current Status** (as of Dec 2025):
- Win Rate: 51.2% (baseline)
- ROI: -4.73%
- Total Bets: 406
- Model: Premier League specialist (16K matches)

**Target**: 55%+ win rate = profitable betting

## Roadmap

### Phase 1 (Current): PL Specialist Model
- [x] Train on 16,000+ Premier League matches
- [x] Implement 2% edge / 55% confidence filters
- [ ] Monitor performance for 20-30 bets

### Phase 2: Player-Level Features
- [ ] Squad valuations (Transfermarkt API)
- [ ] Injury tracking (API-Football)
- [ ] Player ratings integration
- Target: 52-54% win rate

### Phase 3: Advanced Metrics
- [ ] Expected Threat (xT) metrics
- [ ] Expected Goals (xG) per team
- [ ] Player performance tracking
- Target: 54-57% win rate

## Configuration

Edit `backend/config/betting_config.yaml`:

```yaml
kelly:
  fraction: 0.25        # Quarter Kelly (conservative)
  min_edge: 0.02        # 2% minimum edge
  min_confidence: 0.55  # 55% confidence threshold
  
bankroll:
  starting: 1000.0      # Virtual starting balance
  min_threshold: 0.10   # Stop at 10% drawdown
```

## Data Sources

- **Historical Data**: Football-Data.co.uk (free CSV downloads)
- **Live Odds**: Placeholder (integrate your own provider)
- **Match Stats**: Calculated from historical results

## Development

### Training a New Model

```bash
# Train Premier League specialist
python3 train_pl_specialist.py

# Train multi-league model
python3 -c "from backend.ml_model import train_model; train_model()"
```

### Running Backtests

```bash
python3 backtest_2024_season.py
```

### Adding New Features

1. Add fields to `Match` model in `backend/database.py`
2. Update feature list in `backend/ml_model.py`
3. Retrain model
4. Run backtest to validate

## API Endpoints

- `GET /stats` - Overall betting statistics
- `GET /bets` - Bet history
- `GET /live-odds` - Current match odds
- `GET /wallet` - Current bankroll
- `POST /manual-bet` - Place manual bet

## Contributing

Pull requests welcome! Focus areas:
- Better feature engineering
- Improved calibration
- Live odds integration
- Player-level data

## Disclaimer

**This is for educational purposes only.** Virtual betting simulation - no real money involved. Gambling can be addictive. If you choose to use this for real betting, do so responsibly.

## License

MIT License - see LICENSE file

## Acknowledgments

- Football-Data.co.uk for historical data
- XGBoost team for the ML framework
- FastAPI and React communities

---

**Status**: Active development | **Win Rate Goal**: 55%+ | **Current**: 51.2%
