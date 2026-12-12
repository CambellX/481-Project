import pytest
import game
import quizzes
from conftest import make_questions


@pytest.fixture
def quiz_id(user_id):
    return quizzes.create_quiz(user_id, "Game Quiz", make_questions(3))


def new_game_dict(players=None, state="lobby"):
    return {
        "players": players or {},
        "state": state,
        "questions": make_questions(2),
        "current": 0,
        "question_start": 1000.0,
        "answers": {},
    }


def test_load_questions(quiz_id):
    qs = game.load_questions(quiz_id)
    assert qs == make_questions(3)


def test_load_questions_unknown_quiz():
    assert game.load_questions("nope") == []


def test_make_code_is_six_digits():
    code = game.make_code()
    assert len(code) == 6 and code.isdigit()


def test_make_code_avoids_codes_in_use(monkeypatch):
    game.games["111111"] = {}
    sequence = iter([list("111111"), list("222222")])
    monkeypatch.setattr(game.random, "choices", lambda *a, **k: next(sequence))
    assert game.make_code() == "222222"


def test_create_game(quiz_id):
    code, host_key = game.create_game(quiz_id, "Game Quiz")
    g = game.games[code]
    assert g["title"] == "Game Quiz"
    assert g["host_key"] == host_key
    assert g["state"] == "lobby"
    assert g["current"] == -1
    assert g["players"] == {}
    assert len(g["questions"]) == 3


def test_each_game_gets_unique_code_and_key(quiz_id):
    code1, key1 = game.create_game(quiz_id, "A")
    code2, key2 = game.create_game(quiz_id, "B")
    assert code1 != code2
    assert key1 != key2


def test_player_names_skips_disconnected():
    g = new_game_dict({
        "p1": {"name": "Ann", "score": 0, "gained": 0, "sid": "s1"},
        "p2": {"name": "Ben", "score": 0, "gained": 0, "sid": None},
    })
    assert game.player_names(g) == ["Ann"]


def test_leaderboard_sorted_by_score_desc():
    g = new_game_dict({
        "p1": {"name": "Low", "score": 100, "gained": 100, "sid": "a"},
        "p2": {"name": "High", "score": 900, "gained": 500, "sid": "b"},
        "p3": {"name": "Mid", "score": 500, "gained": 0, "sid": None},
    })
    board = game.leaderboard(g)
    assert [p["name"] for p in board] == ["High", "Mid", "Low"]
    assert board[0] == {"name": "High", "score": 900, "gained": 500}


def test_leaderboard_empty():
    assert game.leaderboard(new_game_dict()) == []


def test_find_player_id():
    g = new_game_dict({"p1": {"name": "Ann", "score": 0, "gained": 0, "sid": "abc"}})
    assert game.find_player_id(g, "abc") == "p1"
    assert game.find_player_id(g, "zzz") is None


def test_question_info_hides_correct_answer(monkeypatch):
    monkeypatch.setattr(game.time, "time", lambda: 1010.0)
    info = game.question_info(new_game_dict())
    assert "correct_index" not in info
    assert info["number"] == 1
    assert info["total"] == 2
    assert info["text"] == "Question 0?"
    assert info["time_limit"] == 20  # 30s limit, 10s elapsed


def test_question_info_time_never_negative(monkeypatch):
    monkeypatch.setattr(game.time, "time", lambda: 5000.0)
    assert game.question_info(new_game_dict())["time_limit"] == 0
