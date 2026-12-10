"""Browser origins allowed to talk to the API (the local dashboard by default).

Override with SMART_BETS_ORIGINS="http://host:port,http://other:port".
"""
import os

ALLOWED_ORIGINS = [o.strip() for o in os.environ.get(
    "SMART_BETS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
