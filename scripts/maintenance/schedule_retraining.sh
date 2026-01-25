#!/bin/bash
# Automated Model Retraining Cron Script
# Add to crontab: 0 3 * * * /path/to/smart_bets/scripts/maintenance/schedule_retraining.sh

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/../.." && pwd )"

# Change to project root
cd "$PROJECT_ROOT"

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run retraining script
python3 scripts/maintenance/auto_retrain.py

# Exit with script's exit code
exit $?
