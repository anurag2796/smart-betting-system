#!/bin/bash

# GitHub Push Script for Smart Betting System

echo "=========================================="
echo "Smart Betting System - GitHub Push"
echo "=========================================="
echo ""

# Check if git is initialized
if [ ! -d ".git" ]; then
    echo "❌ Git not initialized. Run this first:"
    echo "  cd /Users/anurag/codebase/ml/smart_bets"
    exit 1
fi

echo "Step 1: Create GitHub Repository"
echo "=================================="
echo ""
echo "Go to: https://github.com/new"
echo ""
echo "Settings:"
echo "  - Name: smart-betting-system"
echo "  - Description: ML-powered football match prediction and automated betting"
echo "  - Public: YES"
echo "  - Initialize with README: NO (we have one)"
echo ""
read -p "Press Enter when repository is created..."
echo ""

echo "Step 2: Enter Your GitHub Username"
echo "==================================="
read -p "GitHub username: " username
echo ""

echo "Step 3: Add Remote and Push"
echo "============================"
REPO_URL="https://github.com/$username/smart-betting-system.git"
echo "Repository URL: $REPO_URL"
echo ""

# Add remote
git remote add origin "$REPO_URL" 2>/dev/null || git remote set-url origin "$REPO_URL"

# Push to GitHub
echo "Pushing to GitHub..."
git branch -M main
git push -u origin main

if [ $? -eq 0 ]; then
    echo ""
    echo "=========================================="
    echo "✅ SUCCESS!"
    echo "=========================================="
    echo ""
    echo "Your repository is live at:"
    echo "https://github.com/$username/smart-betting-system"
    echo ""
    echo "Next steps:"
    echo "1. Add repository topics: machine-learning, betting, python, react, xgboost"
    echo "2. Enable GitHub Issues"
    echo "3. Add repository description on GitHub"
    echo ""
else
    echo ""
    echo "❌ Push failed. Common issues:"
    echo "  - Repository doesn't exist on GitHub"
    echo "  - Wrong username"
    echo "  - Need to authenticate (use GitHub CLI or personal access token)"
    echo ""
    echo "For authentication, you may need:"
    echo "  gh auth login  (if using GitHub CLI)"
    echo "  OR"
    echo "  Personal Access Token from: https://github.com/settings/tokens"
fi
