# Remote Server Setup Guide

This guide helps you set up and run the smart_bets project on the remote server (queeg.cs.rit.edu).

## 1. Initial Sync

First, make the sync script executable and run it:

```bash
chmod +x sync_to_remote.sh
./sync_to_remote.sh
```

This will copy all code, data files (databases, models, CSV data), and configuration files to the remote server while excluding:
- Virtual environments (`venv/`, `.venv/`)
- Cache files (`__pycache__/`, `*.pyc`)
- Log files (`*.log`)
- Git repository (`.git/`)
- Node modules (`node_modules/`)

## 2. Connect to Remote Server

```bash
ssh queeg
```

## 3. Set Up Python Environment on Remote

Once connected to the remote server:

```bash
# Navigate to project directory
cd /home/stu22/s18/al5150/codebase/ml/smart_bets

# Check Python version (should be 3.8+)
python3 --version

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

## 4. Set Up Environment Variables

```bash
# Copy the example environment file
cp .env.example .env

# Edit with your API keys (use nano or vi)
nano .env
```

**Important:** Since you synced the databases and model files, you won't need to use API tokens for most operations. The data is already populated locally.

## 5. Verify Data Files

Check that all important files were synced:

```bash
# Check databases
ls -lh *.db

# Check model files
ls -lh *.pkl *.pth *.json

# Check historical data
ls -lh data/historical/

# Check squad values cache
ls -lh data/squad_values/
```

## 6. Run Your Scripts

```bash
# Activate virtual environment (if not already active)
source venv/bin/activate

# Run validation script
python validate_multi_league_data.py

# Run other scripts as needed
python compare_models.py
python backfill_player_ratings.py
python backfill_squad_values.py
```

## 7. Running Backend Services (Optional)

If you need to run the backend API:

```bash
# Option 1: Using uvicorn directly
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# Option 2: Using the provided script
./run_backend_websocket.sh
```

## 8. Updating Code from Local

Whenever you make changes locally, simply run the sync script again:

```bash
./sync_to_remote.sh
```

This will only sync changed files (rsync is smart about this).

## 9. Running Long Jobs

For long-running processes, use `screen` or `tmux`:

```bash
# Start a screen session
screen -S smart_bets

# Run your command
python run_automated_betting.py

# Detach from screen: Press Ctrl+A, then D

# Reattach later
screen -r smart_bets

# List all screens
screen -ls
```

## 10. Disk Space Considerations

Check available disk space:

```bash
df -h ~
du -sh /home/stu22/s18/al5150/codebase/ml/smart_bets
```

The databases and model files are relatively large:
- `smart_bets.db`: Contains all match data, odds, bets
- `model_xgb.json`: ~14MB (XGBoost model)
- `model_pl_specialist.json`: ~7MB
- Historical CSV data: ~50 files

## Troubleshooting

### Permission Denied
```bash
chmod +x *.sh
chmod +x *.py
```

### Module Not Found
Make sure virtual environment is activated:
```bash
source venv/bin/activate
```

### Database Locked
Only one process can write to SQLite at a time. Check for other processes:
```bash
ps aux | grep python
```

### Out of Memory
Monitor memory usage:
```bash
free -h
top
```

Consider using smaller batch sizes or processing data in chunks.
