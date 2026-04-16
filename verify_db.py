import sys
from pathlib import Path

# Add project root to sys.path
root = Path(__file__).parent
sys.path.append(str(root))

from utils.database import init_db, get_conn

def verify():
    print("Initializing database...")
    init_db()
    
    conn = get_conn()
    users = conn.execute("SELECT username, gender FROM users").fetchall()
    print("\nSeeded Users and Genders:")
    for u in users:
        print(f"- {u['username']}: {u['gender']}")
    
    shuttles = conn.execute("SELECT * FROM tickets").fetchall()
    print(f"\nTotal tickets in DB: {len(shuttles)}")
    
    conn.close()
    print("\nVerification Complete.")

if __name__ == "__main__":
    verify()
