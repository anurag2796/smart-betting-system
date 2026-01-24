
import os
import torch
import logging

logger = logging.getLogger(__name__)

def get_xgboost_device_params():
    """
    Detects available hardware and returns optimal XGBoost parameters.
    Returns dictionary with 'device', 'tree_method', etc.
    """
    params = {}
    
    # 1. Check for NVIDIA GPU (CUDA)
    if torch.cuda.is_available():
        logger.info(f"🚀 CUDA GPU Detected: {torch.cuda.get_device_name(0)}")
        params['device'] = 'cuda'
        params['tree_method'] = 'hist' # XGBoost 2.0+ standard
        return params

    # 2. Check for MacOS MPS (Apple Silicon)
    # Note: XGBoost support for MPS is experimental/limited.
    # As of early 2025, XGBoost mostly runs on CPU on Mac, but 'hist' tree method is fast.
    # We will stick to CPU ('hist') for Mac for stability, unless user strictly requests otherwise.
    # But user asked for "full resources". Fast CPU multicore is often better than experimental MPS for trees.
    if torch.backends.mps.is_available():
        logger.info("🍎 Apple Silicon (MPS) Detected. Using optimized CPU Histogram method.")
        # XGBoost doesn't have native 'mps' device yet.
        params['device'] = 'cpu'
        params['tree_method'] = 'hist'
        params['nthread'] = os.cpu_count() # Use all cores
        return params
        
    # 3. Default to CPU
    logger.info("💻 Standard CPU Detected.")
    params['device'] = 'cpu'
    params['tree_method'] = 'hist'
    params['nthread'] = os.cpu_count()
    
    return params
