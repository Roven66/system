import sqlite3

conn = sqlite3.connect("database.db")
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT
)
""")

users = [
    ("admin", "admin123", "admin"),
    ("driver01", "driver123", "driver")
]

for u in users:
    try:
        cur.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", u)
    except:
        pass

conn.commit()
conn.close()
print("Database initialized.")
