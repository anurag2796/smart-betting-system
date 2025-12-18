import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# Credentials
DB_USER = "postgres"
DB_PASS = "Coloreal@1"
DB_HOST = "localhost"
DB_PORT = "5432"

try:
    # Connect to default 'postgres' db
    con = psycopg2.connect(
        dbname="postgres",
        user=DB_USER,
        password=DB_PASS,
        host=DB_HOST,
        port=DB_PORT
    )
    
    con.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cursor = con.cursor()
    
    # Check if exists
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'smart_bets'")
    exists = cursor.fetchone()
    
    if not exists:
        print("Creating database smart_bets...")
        cursor.execute("CREATE DATABASE smart_bets")
        print("Database created successfully.")
    else:
        print("Database smart_bets already exists.")
        
    cursor.close()
    con.close()
    
except Exception as e:
    print(f"Error creating database: {e}")
