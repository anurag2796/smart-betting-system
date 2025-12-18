# Smart Betting System - TODO

**Last Updated:** 2025-12-17  
**Current Status:** Live betting with PL specialist model, monitoring performance

---

## ✅ COMPLETED (Recent Session)

### Data Infrastructure
- [x] Downloaded 50 CSV files from Football-Data.co.uk (10 years, 5 leagues)
- [x] Imported 14,205 new matches (total: 18,390 in database)
- [x] Fixed `load_training_data()` to use ORM (loads real odds now)
- [x] Verified 97% of data has real odds (1.02-41.00 range)

### Model Improvements  
- [x] Trained Premier League specialist model (16,633 PL-only matches)
- [x] Deployed PL specialist as active model
- [x] Lowered betting filters (5%→2% edge, 60%→55% confidence)
- [x] Fixed bankroll protection thresholds

### Testing & Validation
- [x] Built realistic backtest framework with real odds
- [x] Validated multi-league model (37.7% win rate - needs work)
- [x] Created comprehensive player features roadmap

---

## 🎯 PHASE 1: Immediate Monitoring (Week 1-2) - IN PROGRESS

**Goal:** Validate PL specialist + lower filters improve performance

### Tasks:
- [ ] Monitor next 20-30 live bets with new setup
- [ ] Track win rate vs 51.2% baseline
- [ ] Document performance trends
- [ ] **Decision Point:** If >50% win rate, proceed to Phase 2

**Expected Win Rate:** 50-52%  
**Current Setup:**
- PL specialist model (16K matches)
- 2% min edge, 55% confidence
- Automated betting every 6 hours

---

## 🚀 PHASE 2: Player-Level Features (Week 3-4)

**Goal:** Add squad values and injury data  
**Expected Impact:** +2-3% win rate (52-54% total)

### 2.1 Squad Values Integration
- [ ] Install `transfermarkt-api` package
- [ ] Create `backend/features/team_value.py`
- [ ] Add fields to Match model (home/away_squad_value)
- [ ] Backfill values for existing matches
- [ ] Add to training features

**Data Source:** Transfermarkt (FREE) | **Effort:** 4-6h | **Impact:** +0.5-1%

### 2.2 Injury & Suspension Data
- [ ] Sign up for API-Football ($30/month)
- [ ] Create `backend/features/injuries.py`
- [ ] Add fields to Match model (missing_players_value, key_players_out)
- [ ] Calculate injury impact scores
- [ ] Add to training features

**Data Source:** API-Football | **Effort:** 8-12h | **Impact:** +1-2%

### 2.3 Retrain & Validate
- [ ] Retrain PL specialist with new features
- [ ] Run backtest on 2024 data
- [ ] Deploy if >52% win rate
- [ ] Monitor live for 2 weeks

---

## 📈 PHASE 3: Advanced Features (Week 5-6)

**Goal:** Add player ratings and xG/xT metrics  
**Expected Impact:** +2-4% win rate (54-57% total = PROFITABLE!)

### 3.1 Player Rating Data
- [ ] Set up SofaScore API access
- [ ] Create `backend/features/player_ratings.py`
- [ ] Add rating fields (avg_player_rating, top_scorer_form, keeper_rating)
- [ ] Add to training features

**Data Source:** SofaScore ($0-20/month) | **Effort:** 12-16h | **Impact:** +1-1.5%

### 3.2 Expected Threat (xT) Metrics
- [ ] Research xT data sources (StatsBomb/Understat/Paid)
- [ ] Create `backend/features/xt_metrics.py`
- [ ] Add xT fields (xt_for, xt_against per team)
- [ ] Add to training features

**Data Source:** TBD ($0-100/month) | **Effort:** 20-30h | **Impact:** +2-3%

### 3.3 Final Validation
- [ ] Retrain with all features
- [ ] Run comprehensive backtest
- [ ] Target: 55%+ win rate = PROFITABLE!
- [ ] Deploy to production

---

## 🔧 TECHNICAL DEBT

### High Priority
- [ ] Add `league_id` to Match model
- [ ] Implement model versioning
- [ ] Create `ModelPerformance` tracking table
- [ ] Build automated retraining pipeline

### Medium Priority
- [ ] Implement concept drift detection
- [ ] Add real-time odds tracking
- [ ] Build ensemble model (specialist + generalist)
- [ ] Create A/B testing framework

---

## 📊 PERFORMANCE TARGETS

| Milestone | Win Rate | ROI | Status |
|-----------|----------|-----|--------|
| Baseline | 51.2% | -4.73% | ✅ Measured |
| Phase 1: PL specialist | 50-52% | -2% to +2% | ⏳ Testing |
| Phase 2: + Player data | 52-54% | +2% to +5% | 🔜 Planned |
| Phase 3: + xT/ratings | 54-57% | +5% to +10% | 🔜 Planned |
| **TARGET** | **>52.4%** | **>3%** | 🎯 Goal |

---

## 🗺️ ROADMAP SUMMARY

**Weeks 1-2:** Deploy PL specialist → Monitor → **Goal: 50-52%**  
**Weeks 3-4:** Add squad values + injuries → **Goal: 52-54%**  
**Weeks 5-6:** Add ratings + xT → **Goal: 54-57% = PROFITABLE!**

**Investment:** 50-60 hours + $30-150/month → **Expected ROI: +5-10%**

---

**See ADVANCED_FEATURES_PLAN.md for detailed implementation guide**
