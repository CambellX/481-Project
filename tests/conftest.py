import json
import pytest

import db
import game as game_module
import quizzes


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Every test gets its own empty SQLite database."""
    monkeypatch.setattr(db, "DATABASE_URL", str(tmp_path / "test.db"))
    db.setup_db()
    yield


@pytest.fixture(autouse=True)
def clear_games():
    """Live games are stored in a module-level dict; keep tests isolated."""
    game_module.games.clear()
    yield
    game_module.games.clear()


@pytest.fixture
def flask_app():
    import app as app_module
    app_module.app.config["TESTING"] = True
    return app_module.app


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


def register_and_login(client, username="alice", email="alice@example.com", password="secret123"):
    client.post("/register", data={"username": username, "email": email, "password": password})
    return client.post("/login", data={"username": username, "password": password})


@pytest.fixture
def auth_client(client):
    """A test client that is already registered and logged in."""
    register_and_login(client)
    return client


@pytest.fixture
def user_id():
    """Insert a user directly and return the id (for non-HTTP tests)."""
    conn = db.get_conn()
    conn.execute(
        "INSERT INTO users (id, username, email, password, created_at) VALUES (?, ?, ?, ?, ?)",
        ("user-1", "bob", "bob@example.com", "hash", 0),
    )
    conn.commit()
    conn.close()
    return "user-1"


def make_questions(n=2, time_limit=30):
    return [
        {
            "text": f"Question {i}?",
            "choices": ["a", "b", "c", "d"],
            "correct_index": i % 4,
            "time_limit": time_limit,
        }
        for i in range(n)
    ]


@pytest.fixture
def saved_quiz(user_id):
    quiz_id = quizzes.create_quiz(user_id, "My Quiz", make_questions(3))
    return quiz_id
