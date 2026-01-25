# Import and include auto-betting router
try:
    from backend.auto_betting.routes import router as auto_betting_router
    app.include_router(auto_betting_router)
    logger.info("Auto-betting router included successfully")
except Exception as e:
    logger.error(f"Failed to include auto-betting router: {e}")
