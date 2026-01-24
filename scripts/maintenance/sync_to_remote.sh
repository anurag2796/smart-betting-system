#!/bin/bash

# Sync script for smart_bets project to remote server
# This script copies code and data while excluding unnecessary files

set -e  # Exit on error

# Configuration
REMOTE_HOST="queeg"
REMOTE_USER="al5150"
REMOTE_PATH="/home/stu22/s18/al5150/codebase/ml/smart_bets"
LOCAL_PATH="/Users/anurag/codebase/ml/smart_bets"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}Starting sync to remote server...${NC}"

# Create remote directory if it doesn't exist
ssh ${REMOTE_HOST} "mkdir -p ${REMOTE_PATH}"

# Sync with rsync
# --include and --exclude patterns are processed in order
rsync -avz --progress \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude '*.pyo' \
  --exclude 'venv/' \
  --exclude 'env/' \
  --exclude '.venv/' \
  --exclude '.env/' \
  --exclude '.git/' \
  --exclude '.pytest_cache/' \
  --exclude 'node_modules/' \
  --exclude '.DS_Store' \
  --exclude '*.log' \
  --exclude 'logs/*.log' \
  --exclude 'backend.log' \
  --exclude 'multi_league_ingestion.log' \
  --exclude 'backfill_log.txt' \
  --include '*.db' \
  --include '*.pkl' \
  --include '*.pth' \
  --include '*.json' \
  --include '*.csv' \
  --include '*.py' \
  --include '*.md' \
  --include '*.txt' \
  --include '*.sh' \
  --include '*.yml' \
  --include '*.yaml' \
  --include '*.ini' \
  --include '.env.example' \
  --include '*/' \
  ${LOCAL_PATH}/ ${REMOTE_HOST}:${REMOTE_PATH}/

echo -e "${GREEN}✓ Sync completed successfully!${NC}"
echo ""
echo "To connect to the remote server, run:"
echo "  ssh ${REMOTE_HOST}"
echo ""
echo "Then navigate to the project:"
echo "  cd ${REMOTE_PATH}"
