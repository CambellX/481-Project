import sqlite3
import pytest
import db


def table_names():
    conn = db.get_conn()
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    conn.close()
    return {r[0] for r in rows}


def test_setup_creates_tables():
    assert {"users", "quizzes", "questions"} <= table_names()


def test_setup_is_idempotent():
    db.setup_db()
    db.setup_db()
    assert {"users", "quizzes", "questions"} <= table_names()


def test_foreign_keys_enabled():
    conn = db.get_conn()
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_username_must_be_unique():
    conn = db.get_conn()
    conn.execute("INSERT INTO users VALUES ('1','u','a@a.com','h',0)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO users VALUES ('2','u','b@b.com','h',0)")
    conn.close()


def test_quiz_requires_existing_owner():
    conn = db.get_conn()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO quizzes VALUES ('q','missing-user','t',0)")
    conn.close()


def test_deleting_quiz_cascades_to_questions(saved_quiz):
    conn = db.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 3
    conn.execute("DELETE FROM quizzes WHERE id = ?", (saved_quiz,))
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0
    conn.close()
