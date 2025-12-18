from backend.database import engine, Base
from sqlalchemy import MetaData

def reset_db():
    print("Dropping all tables...")
    Base.metadata.drop_all(bind=engine)
    print("Tables dropped.")
    
    print("Creating all tables...")
    Base.metadata.create_all(bind=engine)
    print("Tables recreated.")

if __name__ == "__main__":
    reset_db()
