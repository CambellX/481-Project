import pytest
import quizzes
from conftest import make_questions


# ---------- validate_question ----------

def valid_question(**overrides):
    q = {"text": "Capital of France?", "choices": ["Paris", "Rome"], "correct_index": 0, "time_limit": 20}
    q.update(overrides)
    return q


def test_validate_question_ok():
    assert quizzes.validate_question(valid_question()) is None


@pytest.mark.parametrize("bad", [None, "string", 5, [], ["a"]])
def test_validate_question_rejects_non_dict(bad):
    assert quizzes.validate_question(bad) == "Malformed input"


@pytest.mark.parametrize("text", ["", "   ", None, 123])
def test_validate_question_rejects_bad_text(text):
    assert quizzes.validate_question(valid_question(text=text)) == "Question text is empty!"


@pytest.mark.parametrize("choices", [[], None, "abc", {"a": 1}])
def test_validate_question_rejects_bad_choices(choices):
    assert quizzes.validate_question(valid_question(choices=choices)) == "Invalid choices!"


@pytest.mark.parametrize("idx", [-1, 2, 99, "0", None, 1.0])
def test_validate_question_rejects_bad_correct_index(idx):
    assert quizzes.validate_question(valid_question(correct_index=idx)) == "Invalid correct answer!"


def test_validate_question_rejects_non_int_time_limit():
    assert quizzes.validate_question(valid_question(time_limit="30")) == "Time limit must be an integer!"


def test_validate_question_time_limit_defaults():
    q = valid_question()
    del q["time_limit"]
    assert quizzes.validate_question(q) is None


# ---------- parse_quiz_data ----------

def test_parse_quiz_data_ok():
    assert quizzes.parse_quiz_data({"name": "Quiz", "questions": make_questions(2)}) is None


@pytest.mark.parametrize("name", ["", "   "])
def test_parse_quiz_data_requires_name(name):
    result = quizzes.parse_quiz_data({"name": name, "questions": make_questions(1)})
    assert result == {"error": "Add a quiz name!"}


def test_parse_quiz_data_requires_questions():
    assert quizzes.parse_quiz_data({"name": "Quiz", "questions": []}) == {"error": "Can't submit empty quiz!"}
    assert quizzes.parse_quiz_data({"name": "Quiz"}) == {"error": "Can't submit empty quiz!"}


def test_parse_quiz_data_reports_question_error():
    result = quizzes.parse_quiz_data({"name": "Quiz", "questions": [valid_question(text="")]})
    assert "Question text is empty!" in result["error"]


# ---------- DB operations ----------

def test_create_and_get_quiz(user_id):
    qs = make_questions(3)
    quiz_id = quizzes.create_quiz(user_id, "Science", qs)

    quiz = quizzes.get_quiz(user_id, quiz_id)
    assert quiz["id"] == quiz_id
    assert quiz["title"] == "Science"
    assert quiz["questions"] == qs


def test_questions_keep_their_order(user_id):
    qs = make_questions(5)
    quiz_id = quizzes.create_quiz(user_id, "Ordered", qs)
    texts = [q["text"] for q in quizzes.get_quiz(user_id, quiz_id)["questions"]]
    assert texts == [q["text"] for q in qs]


def test_get_quiz_wrong_owner_returns_none(saved_quiz):
    assert quizzes.get_quiz("someone-else", saved_quiz) is None


def test_get_quiz_missing_returns_none(user_id):
    assert quizzes.get_quiz(user_id, "does-not-exist") is None


def test_create_quiz_rolls_back_on_failure(user_id):
    bad = [{"text": "ok", "choices": ["a"], "correct_index": 0}]  # missing time_limit -> KeyError
    with pytest.raises(RuntimeError):
        quizzes.create_quiz(user_id, "Broken", bad)
    assert quizzes.show_quizzes(user_id) == []


def test_create_quiz_with_unknown_owner_fails():
    with pytest.raises(RuntimeError):
        quizzes.create_quiz("ghost", "Nope", make_questions(1))


def test_show_quizzes_only_returns_owned(user_id):
    quizzes.create_quiz(user_id, "Mine", make_questions(1))
    listing = quizzes.show_quizzes(user_id)
    assert [q["title"] for q in listing] == ["Mine"]
    assert set(listing[0]) == {"id", "title", "updated_at"}
    assert quizzes.show_quizzes("another-user") == []


def test_show_quizzes_newest_first(user_id, monkeypatch):
    times = iter([100, 200, 300])
    monkeypatch.setattr(quizzes.time, "time", lambda: next(times))
    quizzes.create_quiz(user_id, "old", make_questions(1))
    quizzes.create_quiz(user_id, "mid", make_questions(1))
    quizzes.create_quiz(user_id, "new", make_questions(1))
    assert [q["title"] for q in quizzes.show_quizzes(user_id)] == ["new", "mid", "old"]


def test_update_quiz_replaces_title_and_questions(user_id, saved_quiz):
    new_qs = make_questions(1)
    new_qs[0]["text"] = "Brand new?"
    assert quizzes.update_quiz(user_id, saved_quiz, "Renamed", new_qs) is True

    quiz = quizzes.get_quiz(user_id, saved_quiz)
    assert quiz["title"] == "Renamed"
    assert len(quiz["questions"]) == 1
    assert quiz["questions"][0]["text"] == "Brand new?"


def test_update_quiz_wrong_owner(saved_quiz):
    assert quizzes.update_quiz("intruder", saved_quiz, "Hacked", make_questions(1)) is False


def test_update_quiz_missing_quiz(user_id):
    assert quizzes.update_quiz(user_id, "nope", "x", make_questions(1)) is False


def test_update_quiz_defaults_time_limit_to_30(user_id, saved_quiz):
    q = {"text": "t", "choices": ["a", "b"], "correct_index": 0}
    assert quizzes.update_quiz(user_id, saved_quiz, "T", [q]) is True
    assert quizzes.get_quiz(user_id, saved_quiz)["questions"][0]["time_limit"] == 30


@pytest.mark.xfail(reason="Known bug: a null name becomes the string 'None' via str() and passes validation", strict=True)
def test_parse_quiz_data_rejects_null_name():
    result = quizzes.parse_quiz_data({"name": None, "questions": make_questions(1)})
    assert result == {"error": "Add a quiz name!"}
