import sqlite3
DATABASE_URL = "database.db"

def get_conn():
    conn = sqlite3.connect(DATABASE_URL)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def setup_db():
    connector = get_conn()
    cursor = connector.cursor()

    cursor.execute(f"""CREATE TABLE IF NOT EXISTS users(
    id TEXT PRIMARY KEY NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    created_at INTEGER NOT NULL
    );
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS quizzes(
    id TEXT PRIMARY KEY NOT NULL UNIQUE,
    owner_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    updated_at INTEGER NOT NULL
    )""")

    # Deleting a quiz will delete its questions as well. requires pragma foreign keys or won't work.
    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS questions(
    quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    text TEXT NOT NULL,
    choices TEXT NOT NULL,
    correct_index INTEGER NOT NULL,
    time_limit INTEGER NOT NULL
    )
    """)

    connector.commit()
    connector.close()