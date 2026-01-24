
from sqlalchemy import create_engine, text
from backend.database import SYNC_DATABASE_URL

def migrate_db():
    engine = create_engine(SYNC_DATABASE_URL)
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE bets ADD COLUMN source VARCHAR DEFAULT 'System'"))
            conn.commit()
            print("Successfully added 'source' column to 'bets' table.")
        except Exception as e:
            if "duplicate column" in str(e) or "already exists" in str(e):
                print("Column 'source' already exists.")
            else:
                print(f"Error migrating DB: {e}")

if __name__ == "__main__":
    migrate_db()
