import sqlite3

def migrate():
    print("Running migration to add 'role' column to 'users' table...")
    conn = sqlite3.connect('backend/parsons_puzzle.db')
    cursor = conn.cursor()
    
    try:
        # Check if column exists
        cursor.execute("PRAGMA table_info(users)")
        columns = [info[1] for info in cursor.fetchall()]
        if 'role' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN role VARCHAR(50) NOT NULL DEFAULT 'STUDENT'")
            conn.commit()
            print("Successfully added 'role' column.")
        else:
            print("'role' column already exists.")
    except Exception as e:
        print(f"Error during migration: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
