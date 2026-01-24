
from sqlalchemy import create_engine, text
from backend.database import SYNC_DATABASE_URL

def migrate_wallets():
    engine = create_engine(SYNC_DATABASE_URL)
    with engine.connect() as conn:
        try:
            # Check if table exists
            result = conn.execute(text("SELECT to_regclass('public.wallets')"))
            if result.scalar() is None:
                print("Table 'wallets' missing. Creating...")
                conn.execute(text("CREATE TABLE wallets (id SERIAL PRIMARY KEY, balance FLOAT DEFAULT 10000.0, owner VARCHAR UNIQUE)"))
                conn.commit()
            
            # 1. Add column if table existed but column didn't
            try:
                conn.execute(text("ALTER TABLE wallets ADD COLUMN owner VARCHAR DEFAULT 'User'"))
                conn.commit()
            except Exception:
                conn.rollback() # Important!
                pass
            
            # 3. Insert System Wallet if missing
            try:
                conn.execute(text("INSERT INTO wallets (balance, owner) VALUES (10000.0, 'System')"))
                conn.commit()
                print("Created System wallet.")
            except Exception as e:
                conn.rollback()
                print(f"System wallet might already exist: {e}")

        except Exception as e:
            if "duplicate column" in str(e) or "already exists" in str(e):
                print("Column 'owner' already exists.")
            else:
                print(f"Error migrating Wallets: {e}")

if __name__ == "__main__":
    migrate_wallets()
