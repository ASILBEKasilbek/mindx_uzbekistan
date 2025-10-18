import sqlite3
from datetime import datetime

DB_NAME = "pomidor.db"

def create_tables():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Foydalanuvchilar jadvali
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        first_name TEXT,
        last_name TEXT,
        phone TEXT,
        username TEXT,
        registered_at TEXT
    )
    """)

    # Pomidor ma'lumotlari jadvali
    c.execute("""
    CREATE TABLE IF NOT EXISTS pomidor (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        count INTEGER,
        date TEXT,
        UNIQUE(user_id, date)
    )
    """)
    conn.commit()
    conn.close()

def register_user(user_id: int, first_name: str, last_name: str, phone: str, username: str):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    registered_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT OR IGNORE INTO users (user_id, first_name, last_name, phone, username, registered_at) VALUES (?, ?, ?, ?, ?, ?)",
              (user_id, first_name, last_name, phone, username, registered_at))
    conn.commit()
    conn.close()

def is_user_registered(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result is not None

def get_user_info(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT first_name, last_name, username FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result

def add_or_update_pomidor(user_id: int, count: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    date = datetime.now().strftime("%Y-%m-%d")
    c.execute("""
    INSERT INTO pomidor (user_id, count, date) 
    VALUES (?, ?, ?) 
    ON CONFLICT(user_id, date) 
    DO UPDATE SET count=excluded.count
    """, (user_id, count, date))
    conn.commit()
    conn.close()

def has_submitted_today(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("SELECT count FROM pomidor WHERE user_id=? AND date=?", (user_id, today))
    result = c.fetchone()
    conn.close()
    return result

def get_today_stats():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("""
    SELECT u.first_name || ' ' || u.last_name AS full_name, p.count 
    FROM pomidor p 
    JOIN users u ON p.user_id = u.user_id 
    WHERE p.date=? 
    ORDER BY p.count DESC
    """, (today,))
    result = c.fetchall()
    conn.close()
    return result

def get_all_stats():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
    SELECT u.first_name || ' ' || u.last_name AS full_name, SUM(p.count) 
    FROM pomidor p 
    JOIN users u ON p.user_id = u.user_id 
    GROUP BY p.user_id 
    ORDER BY SUM(p.count) DESC
    """)
    result = c.fetchall()
    conn.close()
    return result

def get_user_history(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
    SELECT date, count 
    FROM pomidor 
    WHERE user_id=? 
    ORDER BY date DESC
    """, (user_id,))
    result = c.fetchall()
    conn.close()
    return result

def get_all_users():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT user_id, first_name || ' ' || last_name AS full_name FROM users")
    result = c.fetchall()
    conn.close()
    return result

def get_total_pomidors():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT SUM(count) FROM pomidor")
    result = c.fetchone()[0]
    conn.close()
    return result or 0

def get_average_daily():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT AVG(daily_count) FROM (SELECT SUM(count) AS daily_count FROM pomidor GROUP BY date)")
    result = c.fetchone()[0]
    conn.close()
    return result or 0