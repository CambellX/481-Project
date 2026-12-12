"""End-to-end tests of the live game using Flask-SocketIO's test client."""
import pytest
import game
import quizzes
from conftest import make_questions


@pytest.fixture
def socketio_app(flask_app):
    import app as app_module
    return app_module.socketio, flask_app


@pytest.fixture
def quiz_id(user_id):
    return quizzes.create_quiz(user_id, "Live Quiz", make_questions(2, time_limit=30))


@pytest.fixture
def running_game(quiz_id):
    code, host_key = game.create_game(quiz_id, "Live Quiz")
    return code, host_key


def connect(socketio_app, cookies=None):
    sio, flask_app = socketio_app
    http = flask_app.test_client()
    for name, value in (cookies or {}).items():
        http.set_cookie(name, value)
    return sio.test_client(flask_app, flask_test_client=http)


def events(client):
    return {e["name"]: e["args"] for e in client.get_received()}


def host_connect(socketio_app, code, host_key):
    host = connect(socketio_app, {f"host_{code}": host_key})
    host.emit("host_join", {"code": code})
    return host


def join_player(socketio_app, code, name):
    p = connect(socketio_app)
    p.emit("player_join", {"code": code, "name": name})
    return p


# ---------- host_join ----------

def test_host_join_with_valid_cookie(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    received = events(host)
    assert "error_msg" not in received
    assert received["lobby_update"] == [[]]
    assert game.games[code]["host_sid"] is not None


def test_host_join_with_wrong_key_rejected(socketio_app, running_game):
    code, _ = running_game
    host = host_connect(socketio_app, code, "wrong-key")
    assert events(host)["error_msg"] == ["Game not found"]
    assert game.games[code]["host_sid"] is None


def test_host_join_unknown_game(socketio_app):
    host = connect(socketio_app)
    host.emit("host_join", {"code": "000000"})
    assert events(host)["error_msg"] == ["Game not found"]


# ---------- player_join ----------

def test_player_join_success(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    host.get_received()

    player = join_player(socketio_app, code, "Ann")
    received = events(player)
    assert received["joined"][0]["name"] == "Ann"
    assert received["joined"][0]["code"] == code
    assert received["joined"][0]["player_id"]
    assert received["lobby_update"] == [["Ann"]]
    assert events(host)["lobby_update"] == [["Ann"]]


def test_player_join_trims_and_truncates_name(socketio_app, running_game):
    code, _ = running_game
    player = join_player(socketio_app, code, "  " + "x" * 50 + "  ")
    assert events(player)["joined"][0]["name"] == "x" * 20


def test_player_join_unknown_code(socketio_app):
    player = join_player(socketio_app, "999999", "Ann")
    assert events(player)["join_error"] == ["No game with that code"]


@pytest.mark.parametrize("name", ["", "   "])
def test_player_join_blank_name(socketio_app, running_game, name):
    code, _ = running_game
    player = join_player(socketio_app, code, name)
    assert events(player)["join_error"] == ["Pick a different nickname"]


def test_player_join_duplicate_name(socketio_app, running_game):
    code, _ = running_game
    join_player(socketio_app, code, "Ann")
    second = join_player(socketio_app, code, "Ann")
    assert events(second)["join_error"] == ["Pick a different nickname"]


def test_player_join_after_game_started(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})

    late = join_player(socketio_app, code, "Late")
    assert events(late)["join_error"] == ["That game already started"]


# ---------- starting & playing ----------

def test_host_start_sends_question_without_answer(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    host.get_received()
    player.get_received()

    host.emit("host_start", {"code": code})

    q = events(player)["question"][0]
    assert q["number"] == 1
    assert q["total"] == 2
    assert "correct_index" not in q
    assert game.games[code]["state"] == "question"


def test_only_host_can_start(socketio_app, running_game):
    code, key = running_game
    host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    player.emit("host_start", {"code": code})
    assert game.games[code]["state"] == "lobby"


def test_host_start_custom_time_limit(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code, "time_limit": 15})
    assert all(q["time_limit"] == 15 for q in game.games[code]["questions"])


@pytest.mark.parametrize("value", [4, 301, "abc", None])
def test_host_start_ignores_out_of_range_time_limit(socketio_app, running_game, value):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code, "time_limit": value})
    assert all(q["time_limit"] == 30 for q in game.games[code]["questions"])


def test_correct_answer_scores_and_ends_question_early(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})
    host.get_received()
    player.get_received()

    correct = game.games[code]["questions"][0]["correct_index"]
    player.emit("player_answer", {"code": code, "choice": correct})

    # host sees the answer count
    assert events(host)["answer_count"] == [{"count": 1, "total": 1}]

    over = events(player)["question_over"][0]
    assert over["correct_index"] == correct
    assert over["leaderboard"][0]["name"] == "Ann"
    assert 500 <= over["leaderboard"][0]["score"] <= 1000
    assert game.games[code]["state"] == "results"


def test_wrong_answer_scores_zero(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})
    player.get_received()

    wrong = (game.games[code]["questions"][0]["correct_index"] + 1) % 4
    player.emit("player_answer", {"code": code, "choice": wrong})

    over = events(player)["question_over"][0]
    assert over["leaderboard"][0]["score"] == 0


def test_player_cannot_answer_twice(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    p1 = join_player(socketio_app, code, "Ann")
    join_player(socketio_app, code, "Ben")  # keeps question open
    host.emit("host_start", {"code": code})

    p1.emit("player_answer", {"code": code, "choice": 0})
    p1.emit("player_answer", {"code": code, "choice": 1})

    answers = game.games[code]["answers"]
    assert len(answers) == 1
    assert list(answers.values())[0]["choice"] == 0


def test_answer_outside_question_state_ignored(socketio_app, running_game):
    code, _ = running_game
    player = join_player(socketio_app, code, "Ann")
    player.emit("player_answer", {"code": code, "choice": 0})
    assert game.games[code]["answers"] == {}


def test_full_game_to_game_over(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})

    for i in range(2):
        correct = game.games[code]["questions"][i]["correct_index"]
        player.emit("player_answer", {"code": code, "choice": correct})
        host.emit("host_next", {"code": code})

    assert game.games[code]["state"] == "finished"
    received = events(player)
    assert "game_over" in received
    assert received["game_over"][0]["leaderboard"][0]["name"] == "Ann"


def test_host_next_only_works_in_results_state(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})
    assert game.games[code]["current"] == 0
    host.emit("host_next", {"code": code})  # still mid-question
    assert game.games[code]["current"] == 0


# ---------- disconnect / rejoin ----------

def test_disconnect_in_lobby_updates_names(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    host.get_received()

    player.disconnect()

    assert events(host)["lobby_update"] == [[]]
    # spot is kept so they can rejoin
    assert len(game.games[code]["players"]) == 1


def test_player_rejoin_restores_session(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    player = join_player(socketio_app, code, "Ann")
    player_id = events(player)["joined"][0]["player_id"]
    host.emit("host_start", {"code": code})
    player.disconnect()

    returning = connect(socketio_app)
    returning.emit("player_rejoin", {"code": code, "player_id": player_id})

    received = events(returning)
    assert received["joined"][0]["name"] == "Ann"
    assert "question" in received  # caught up to the current question


def test_player_rejoin_fails_for_unknown_player(socketio_app, running_game):
    code, _ = running_game
    client = connect(socketio_app)
    client.emit("player_rejoin", {"code": code, "player_id": "nope"})
    assert "rejoin_failed" in events(client)


def test_player_rejoin_fails_for_unknown_game(socketio_app):
    client = connect(socketio_app)
    client.emit("player_rejoin", {"code": "000000", "player_id": "x"})
    assert "rejoin_failed" in events(client)


def test_host_reconnect_gets_current_state(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    join_player(socketio_app, code, "Ann")
    host.emit("host_start", {"code": code})
    host.disconnect()

    host2 = host_connect(socketio_app, code, key)
    received = events(host2)
    assert "question" in received
    assert received["answer_count"] == [{"count": 0, "total": 1}]


def test_lobby_players_who_left_are_dropped_on_start(socketio_app, running_game):
    code, key = running_game
    host = host_connect(socketio_app, code, key)
    leaver = join_player(socketio_app, code, "Gone")
    join_player(socketio_app, code, "Stays")
    leaver.disconnect()
    host.emit("host_start", {"code": code})
    names = [p["name"] for p in game.games[code]["players"].values()]
    assert names == ["Stays"]
