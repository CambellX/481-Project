import jwt
import pytest
import app as app_module
import db
import game
import open_trivia
import quizzes
from conftest import make_questions, register_and_login


def quiz_payload(name="Quiz", n=2):
    return {"name": name, "questions": make_questions(n)}


def user_id_of(username):
    conn = db.get_conn()
    row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return row[0]


# ---------- registration ----------

def test_register_page_renders(client):
    assert client.get("/register").status_code == 200


def test_register_success_redirects_to_login(client):
    r = client.post("/register", data={"username": "alice", "email": "alice@example.com", "password": "secret123"})
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_register_stores_hashed_password(client):
    client.post("/register", data={"username": "alice", "email": "alice@example.com", "password": "secret123"})
    conn = db.get_conn()
    stored = conn.execute("SELECT password FROM users").fetchone()[0]
    conn.close()
    assert stored != "secret123"
    assert len(stored) == 64


def test_register_duplicate_username(client):
    data = {"username": "alice", "email": "alice@example.com", "password": "secret123"}
    client.post("/register", data=data)
    r = client.post("/register", data={**data, "email": "other@example.com"})
    assert r.status_code == 200
    assert b"Username already taken" in r.data


@pytest.mark.parametrize("data,expected", [
    ({"username": "", "email": "a@b.com", "password": "secret123"}, b"6+ chars"),
    ({"username": "u", "email": "", "password": "secret123"}, b"6+ chars"),
    ({"username": "u", "email": "a@b.com", "password": "short"}, b"6+ chars"),
    ({"username": "u", "email": "not-an-email", "password": "secret123"}, b"valid email"),
])
def test_register_validation(client, data, expected):
    r = client.post("/register", data=data)
    assert r.status_code == 200
    assert expected in r.data


# ---------- login / logout ----------

def test_login_page_renders(client):
    assert client.get("/login").status_code == 200


def test_login_success_sets_httponly_cookie(client):
    r = register_and_login(client)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/dashboard")
    cookie = r.headers["Set-Cookie"]
    assert cookie.startswith("token=")
    assert "HttpOnly" in cookie


def test_login_token_contains_user_id(client):
    r = register_and_login(client)
    token = r.headers["Set-Cookie"].split("token=")[1].split(";")[0]
    payload = jwt.decode(token, app_module.SECRET, algorithms=[app_module.ALGO])
    assert payload["sub"] == user_id_of("alice")
    assert payload["exp"] > payload["iat"]


def test_login_wrong_password(client):
    client.post("/register", data={"username": "alice", "email": "alice@example.com", "password": "secret123"})
    r = client.post("/login", data={"username": "alice", "password": "wrong"})
    assert r.status_code == 200
    assert b"Invalid username or password" in r.data


def test_login_unknown_user(client):
    r = client.post("/login", data={"username": "ghost", "password": "whatever"})
    assert b"Invalid username or password" in r.data


def test_logout_clears_cookie(auth_client):
    r = auth_client.get("/api/logout")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert "token=;" in r.headers["Set-Cookie"]


# ---------- auth protection ----------

PROTECTED_GETS = ["/dashboard", "/create_quiz", "/import_trivia", "/my_quizzes", "/host", "/api/fetch_trivia_categories"]


@pytest.mark.parametrize("path", PROTECTED_GETS)
def test_protected_pages_redirect_when_logged_out(client, path):
    r = client.get(path)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


@pytest.mark.parametrize("path", ["/api/create_quiz", "/api/edit_quiz/x", "/api/delete_quiz/x", "/api/fetch_trivia_questions"])
def test_protected_posts_redirect_when_logged_out(client, path):
    r = client.post(path, json={})
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_invalid_token_redirects_and_clears_cookie(client):
    client.set_cookie("token", "garbage")
    r = client.get("/dashboard")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert "token=;" in r.headers["Set-Cookie"]


def test_token_signed_with_other_secret_rejected(client):
    forged = jwt.encode({"sub": "x", "exp": 9999999999}, "other-secret", algorithm="HS256")
    client.set_cookie("token", forged)
    assert client.get("/dashboard").status_code == 302


def test_expired_token_rejected(client):
    expired = jwt.encode({"sub": "x", "exp": 1}, app_module.SECRET, algorithm="HS256")
    client.set_cookie("token", expired)
    assert client.get("/dashboard").status_code == 302


# ---------- public pages ----------

def test_index_redirects_to_dashboard(client):
    r = client.get("/")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/dashboard")


def test_join_page_is_public(client):
    assert client.get("/join").status_code == 200


# ---------- authenticated pages ----------

@pytest.mark.parametrize("path", ["/dashboard", "/create_quiz", "/import_trivia", "/my_quizzes", "/host"])
def test_authenticated_pages_render(auth_client, path):
    assert auth_client.get(path).status_code == 200


# ---------- quiz API ----------

def test_create_quiz_api(auth_client):
    r = auth_client.post("/api/create_quiz", json=quiz_payload("Geography"))
    quiz_id = r.get_json()["id"]
    stored = quizzes.get_quiz(user_id_of("alice"), quiz_id)
    assert stored["title"] == "Geography"
    assert len(stored["questions"]) == 2


def test_create_quiz_api_validation_error(auth_client):
    r = auth_client.post("/api/create_quiz", json={"name": "", "questions": []})
    assert r.get_json() == {"error": "Add a quiz name!"}


def test_create_quiz_api_empty_questions(auth_client):
    r = auth_client.post("/api/create_quiz", json={"name": "Q", "questions": []})
    assert r.get_json() == {"error": "Can't submit empty quiz!"}


def test_view_and_edit_pages_show_own_quiz(auth_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload("Mine")).get_json()["id"]
    assert auth_client.get(f"/my_quizzes/view/{quiz_id}").status_code == 200
    assert auth_client.get(f"/my_quizzes/edit/{quiz_id}").status_code == 200


def test_view_missing_quiz_redirects(auth_client):
    r = auth_client.get("/my_quizzes/view/nope")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/my_quizzes")


def test_edit_missing_quiz_redirects(auth_client):
    r = auth_client.get("/my_quizzes/edit/nope")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/dashboard")


def test_edit_quiz_api(auth_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload("Old")).get_json()["id"]
    r = auth_client.post(f"/api/edit_quiz/{quiz_id}", json=quiz_payload("  New Title  ", n=1))
    assert r.get_json() == {"id": quiz_id}
    stored = quizzes.get_quiz(user_id_of("alice"), quiz_id)
    assert stored["title"] == "New Title"
    assert len(stored["questions"]) == 1


def test_edit_quiz_api_not_found(auth_client):
    r = auth_client.post("/api/edit_quiz/nope", json=quiz_payload())
    assert r.get_json() == {"error": "Quiz not found"}


def test_edit_quiz_api_validation(auth_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload()).get_json()["id"]
    r = auth_client.post(f"/api/edit_quiz/{quiz_id}", json={"name": "", "questions": make_questions(1)})
    assert "error" in r.get_json()


def test_delete_quiz_api(auth_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload()).get_json()["id"]
    r = auth_client.post(f"/api/delete_quiz/{quiz_id}")
    assert r.get_json() == {"Result": "Quiz has been deleted"}
    assert quizzes.get_quiz(user_id_of("alice"), quiz_id) is None
    conn = db.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0
    conn.close()


def test_delete_quiz_api_not_found(auth_client):
    r = auth_client.post("/api/delete_quiz/nope")
    assert r.get_json() == {"Error": "Failed to delete quiz"}


# ---------- cross-user isolation ----------

@pytest.fixture
def other_client(flask_app):
    c = flask_app.test_client()
    register_and_login(c, username="mallory", email="mallory@example.com")
    return c


def test_cannot_view_edit_or_delete_another_users_quiz(auth_client, other_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload("Private")).get_json()["id"]

    assert other_client.get(f"/my_quizzes/view/{quiz_id}").status_code == 302
    assert other_client.post(f"/api/edit_quiz/{quiz_id}", json=quiz_payload("Hacked")).get_json() == {"error": "Quiz not found"}
    assert "Error" in other_client.post(f"/api/delete_quiz/{quiz_id}").get_json()
    assert quizzes.get_quiz(user_id_of("alice"), quiz_id)["title"] == "Private"


def test_cannot_host_another_users_quiz(auth_client, other_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload()).get_json()["id"]
    r = other_client.get(f"/host/{quiz_id}")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/host")
    assert game.games == {}


# ---------- trivia API ----------

def test_fetch_categories(auth_client, monkeypatch):
    cats = {"trivia_categories": [{"id": 9, "name": "General"}]}
    monkeypatch.setattr(open_trivia, "get_open_trivia_categories", lambda: cats)
    assert auth_client.get("/api/fetch_trivia_categories").get_json() == cats


def test_fetch_trivia_questions(auth_client, monkeypatch):
    fake = make_questions(2)
    calls = {}

    def fake_fetch(n, cat, diff, typ):
        calls["args"] = (n, cat, diff, typ)
        return fake

    monkeypatch.setattr(open_trivia, "fetch_trivia_question", fake_fetch)
    r = auth_client.post("/api/fetch_trivia_questions", json={
        "num_questions": 2, "category": 9, "difficulty": "easy", "type": "multiple"})
    assert r.get_json() == {"questions": fake}
    assert calls["args"] == (2, 9, "easy", "multiple")


def test_fetch_trivia_questions_validation_error(auth_client):
    r = auth_client.post("/api/fetch_trivia_questions", json={
        "num_questions": 999, "type": "multiple"})
    assert "between 1 and 50" in r.get_json()["error"]


# ---------- hosting ----------

def test_host_flow_creates_game_and_sets_cookie(auth_client):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload("Hosted")).get_json()["id"]

    r = auth_client.get(f"/host/{quiz_id}")
    assert r.status_code == 302
    code = r.headers["Location"].rsplit("/", 1)[1]
    assert code in game.games
    set_cookie = r.headers["Set-Cookie"]
    assert f"host_{code}=" in set_cookie and "HttpOnly" in set_cookie

    page = auth_client.get(f"/game/{code}")
    assert page.status_code == 200
    assert code.encode() in page.data


def test_host_nonexistent_quiz_redirects(auth_client):
    r = auth_client.get("/host/nope")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/host")


def test_game_page_requires_host_cookie(auth_client, flask_app):
    quiz_id = auth_client.post("/api/create_quiz", json=quiz_payload()).get_json()["id"]
    code = auth_client.get(f"/host/{quiz_id}").headers["Location"].rsplit("/", 1)[1]

    # a different browser session (no host cookie) cannot see the host page
    intruder = flask_app.test_client()
    register_and_login(intruder, username="eve", email="eve@example.com")
    r = intruder.get(f"/game/{code}")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/host")


def test_game_page_unknown_code_redirects(auth_client):
    r = auth_client.get("/game/000000")
    assert r.status_code == 302


def test_get_local_ip_falls_back_to_localhost(monkeypatch):
    class BoomSocket:
        def __init__(self, *a, **k): pass
        def connect(self, addr): raise OSError("no network")
        def close(self): pass

    monkeypatch.setattr(app_module.socket, "socket", BoomSocket)
    assert app_module.get_local_ip() == "localhost"


def test_get_logged_in_user(auth_client, flask_app):
    with auth_client:
        auth_client.get("/dashboard")
        from flask import request  # noqa: F401
        user = app_module.getLoggedInUser()
        assert user["username"] == "alice"
