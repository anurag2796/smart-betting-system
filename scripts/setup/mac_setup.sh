#!/bin/bash

echo "🍎 Setting up Smart Betting System for Mac..."

# 1. Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install via Homebrew: brew install python"
    exit 1
fi

# 2. Create Virtual Environment
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment (.venv)..."
    python3 -m venv .venv
fi

# 3. Install Dependencies
echo "⬇️  Installing Python dependencies..."
source .venv/bin/activate
pip install --upgrade pip

# Mac Specific: Ensure torch is installed efficiently
# Standard pip install torch usually works for MPS, but explicitly checking doesn't hurt.
pip install -r requirements.txt

# 4. Check Node/NPM
if command -v npm &> /dev/null; then
    echo "📦 Installing Frontend dependencies..."
    cd frontend
    npm install
    cd ..
else
    echo "⚠️  npm not found. Frontend skipped."
    echo "   Install Node.js to run the dashboard: brew install node"
fi

# 5. Local Config Tip
if [ ! -f "backend/config/betting_config.local.yaml" ]; then
    echo "ℹ️  Tip: You can create 'backend/config/betting_config.local.yaml' to override settings for this Mac."
fi

echo "✅ Setup Complete!"
echo "   To run: source .venv/bin/activate && python3 run_betting.py"
