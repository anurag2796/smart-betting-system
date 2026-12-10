import os
import tempfile

# Must run before backend.database is imported: every test gets a throwaway database.
os.environ["SMART_BETS_DB"] = os.path.join(tempfile.mkdtemp(prefix="smart-bets-test-"), "test.db")

import datetime as dt  # noqa: E402

from backend.database import Base, Match, Team, SyncSessionLocal, sync_engine  # noqa: E402

Base.metadata.create_all(sync_engine)
with SyncSessionLocal() as s:
    home, away = Team(name="Home FC"), Team(name="Away FC")
    s.add_all([home, away])
    s.flush()
    s.add(Match(date=dt.datetime(2026, 1, 1), home_team_id=home.id, away_team_id=away.id, league_id=39))
    s.commit()
