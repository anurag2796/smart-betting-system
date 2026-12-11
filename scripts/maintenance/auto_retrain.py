#!/usr/bin/env python3
"""
Automated Model Retraining Script
Retrains the XGBoost model when new settled matches are available.
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import logging

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.paths import LOGS_DIR, MODELS_DIR
from backend.ml_model import load_training_data
from backend.database import SyncSessionLocal, Match, ModelVersion
import xgboost as xgb
import json

# Setup logging
os.makedirs(LOGS_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'retraining.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
MIN_NEW_MATCHES = 10  # Minimum new matches to trigger retraining
MIN_HOURS_SINCE_LAST_TRAIN = 24  # Minimum hours between retrains
MODEL_DIR = MODELS_DIR

def should_retrain():
    """Check if retraining is needed based on triggers."""
    session = SyncSessionLocal()
    
    try:
        # Check last model version
        last_model = session.query(ModelVersion).order_by(
            ModelVersion.created_at.desc()
        ).first()
        
        if not last_model:
            logger.info("No previous model found. Retraining required.")
            return True, 0
        
        # Check time since last train
        hours_since_train = (datetime.utcnow() - last_model.created_at).total_seconds() / 3600
        if hours_since_train < MIN_HOURS_SINCE_LAST_TRAIN:
            logger.info(f"Only {hours_since_train:.1f} hours since last train. Skipping.")
            return False, last_model.training_dataset_size
        
        # Check new settled matches
        total_settled = session.query(Match).filter(
            Match.full_time_result.isnot(None)
        ).count()
        
        new_matches = total_settled - (last_model.training_dataset_size or 0)
        
        if new_matches < MIN_NEW_MATCHES:
            logger.info(f"Only {new_matches} new matches. Need {MIN_NEW_MATCHES}. Skipping.")
            return False, last_model.training_dataset_size
        
        logger.info(f"Retraining triggered: {new_matches} new matches, {hours_since_train:.1f} hours since last train.")
        return True, last_model.training_dataset_size
        
    finally:
        session.close()

def retrain_model():
    """Retrain the model and save with versioning."""
    logger.info("="*70)
    logger.info("Starting Automated Model Retraining")
    logger.info("="*70)
    
    # Check if retraining needed
    should_train, last_train_size = should_retrain()
    if not should_train:
        logger.info("Retraining skipped based on triggers.")
        return
    
    # Load training data
    logger.info("Loading training data...")
    try:
        X, y, dates = load_training_data(include_odds=False)
    except Exception as e:
        logger.error(f"Failed to load training data: {e}")
        return
    
    if len(X) < 100:
        logger.warning(f"Not enough data ({len(X)} matches). Skipping retraining.")
        return
    
    logger.info(f"Loaded {len(X)} matches for training.")
    
    # XGBoost parameters (using optimized hyperparameters)
    params = {
        'max_depth': 8,
        'eta': 0.037,
        'objective': 'multi:softprob',
        'num_class': 3,
        'eval_metric': 'mlogloss',
        'tree_method': 'hist',
        'min_child_weight': 3,
        'subsample': 0.710,
        'colsample_bytree': 0.766,
        'gamma': 0.468,
        'reg_lambda': 0.051,
        'reg_alpha': 0.205
    }
    
    # Train model
    logger.info("Training XGBoost model...")
    dtrain = xgb.DMatrix(X, label=y)
    
    try:
        model = xgb.train(
            params,
            dtrain,
            num_boost_round=500,
            verbose_eval=False
        )
        logger.info("Training complete.")
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return
    
    # Calculate log loss on training data (as validation metric)
    preds = model.predict(dtrain)
    from sklearn.metrics import log_loss
    train_log_loss = log_loss(y, preds)
    logger.info(f"Training Log Loss: {train_log_loss:.4f}")
    
    # Save model with version
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    model_filename = f"model_v{timestamp}.json"
    model_path = os.path.join(MODEL_DIR, model_filename)
    
    os.makedirs(MODEL_DIR, exist_ok=True)
    model.save_model(model_path)
    logger.info(f"Model saved to: {model_path}")
    
    # Also save as "latest" for easy loading
    latest_path = os.path.join(MODEL_DIR, "model_xgb.json")
    model.save_model(latest_path)
    logger.info(f"Model also saved as: {latest_path}")
    
    # Record in database
    session = SyncSessionLocal()
    try:
        model_version = ModelVersion(
            model_type=f"xgb_auto_v{timestamp}",
            hyperparameters=json.dumps(params),
            training_dataset_size=len(X),
            validation_log_loss=train_log_loss,
            created_at=datetime.utcnow()
        )
        session.add(model_version)
        session.commit()
        logger.info(f"Model version recorded in database (ID: {model_version.id})")
    except Exception as e:
        logger.error(f"Failed to record model version: {e}")
        session.rollback()
    finally:
        session.close()
    
    logger.info("="*70)
    logger.info("Automated Retraining Complete!")
    logger.info("="*70)

if __name__ == "__main__":
    retrain_model()
