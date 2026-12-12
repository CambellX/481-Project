import pytest
import open_trivia


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def valid_params(**overrides):
    p = {"num_questions": 10, "category": 9, "difficulty": "easy", "type": "multiple"}
    p.update(overrides)
    return p


# ---------- validate_trivia_parameters ----------

def test_validate_ok():
    assert open_trivia.validate_trivia_parameters(valid_params()) is None


def test_validate_optional_fields_can_be_none():
    assert open_trivia.validate_trivia_parameters(valid_params(category=None, difficulty=None)) is None


@pytest.mark.parametrize("amount", [0, 51, -3, 100])
def test_validate_amount_out_of_range(amount):
    assert "between 1 and 50" in open_trivia.validate_trivia_parameters(valid_params(num_questions=amount))


@pytest.mark.parametrize("amount", ["10", 5.5])
def test_validate_amount_wrong_type(amount):
    # strings raise TypeError when compared to ints, floats pass the range check
    # but fail isinstance; accept either rejection style here
    try:
        result = open_trivia.validate_trivia_parameters(valid_params(num_questions=amount))
    except TypeError:
        return
    assert result is not None


@pytest.mark.xfail(reason="Known bug: missing num_questions raises TypeError instead of returning an error", raises=TypeError, strict=True)
def test_validate_missing_amount_returns_error():
    result = open_trivia.validate_trivia_parameters({"type": "multiple"})
    assert result == "Number of questions must be an int between 1 and 50!"


def test_validate_bad_category():
    assert open_trivia.validate_trivia_parameters(valid_params(category="9")) == "Invalid category!"


def test_validate_bad_difficulty():
    assert open_trivia.validate_trivia_parameters(valid_params(difficulty="impossible")) == "Invalid difficulty!"


@pytest.mark.parametrize("t", ["boolean", None, ""])
def test_validate_bad_type(t):
    assert open_trivia.validate_trivia_parameters(valid_params(type=t)) == "Invalid question type!"


# ---------- get_open_trivia_categories ----------

def test_get_categories(monkeypatch):
    cats = [{"id": 9, "name": "General Knowledge"}]
    seen = {}

    def fake_get(url, **kwargs):
        seen["url"] = url
        return FakeResponse({"trivia_categories": cats})

    monkeypatch.setattr(open_trivia.requests, "get", fake_get)
    assert open_trivia.get_open_trivia_categories() == cats
    assert seen["url"].endswith("/api_category.php")


def test_get_categories_missing_key(monkeypatch):
    monkeypatch.setattr(open_trivia.requests, "get", lambda *a, **k: FakeResponse({}))
    assert open_trivia.get_open_trivia_categories() == []


# ---------- fetch_trivia_question ----------

def test_fetch_questions_unescapes_html_and_tracks_correct_index(monkeypatch):
    payload = {
        "response_code": 0,
        "results": [{
            "question": "In Overwatch, what is L&uacute;cio&#039;s name?",
            "correct_answer": "L&uacute;cio",
            "incorrect_answers": ["Tracer", "Mercy &amp; Co", "Genji"],
        }],
    }
    monkeypatch.setattr(open_trivia.requests, "get", lambda *a, **k: FakeResponse(payload))

    result = open_trivia.fetch_trivia_question(1, 15, "easy", "multiple")

    assert len(result) == 1
    q = result[0]
    assert q["text"] == "In Overwatch, what is Lúcio's name?"
    assert sorted(q["choices"]) == sorted(["Lúcio", "Tracer", "Mercy & Co", "Genji"])
    assert q["choices"][q["correct_index"]] == "Lúcio"
    assert q["time_limit"] == 30


def test_fetch_questions_correct_index_after_shuffle(monkeypatch):
    payload = {
        "response_code": 0,
        "results": [{"question": "Q", "correct_answer": "right", "incorrect_answers": ["w1", "w2", "w3"]}] * 25,
    }
    monkeypatch.setattr(open_trivia.requests, "get", lambda *a, **k: FakeResponse(payload))
    for q in open_trivia.fetch_trivia_question(25, None, None, "multiple"):
        assert q["choices"][q["correct_index"]] == "right"


def test_fetch_questions_api_error_returns_none(monkeypatch):
    monkeypatch.setattr(open_trivia.requests, "get", lambda *a, **k: FakeResponse({"response_code": 5}))
    assert open_trivia.fetch_trivia_question(5, None, None, "multiple") is None


def test_fetch_questions_sends_expected_params(monkeypatch):
    captured = {}

    def fake_get(url, params=None):
        captured["params"] = params
        return FakeResponse({"response_code": 0, "results": []})

    monkeypatch.setattr(open_trivia.requests, "get", fake_get)
    assert open_trivia.fetch_trivia_question(7, 12, "hard", "multiple") == []
    assert captured["params"] == {"amount": 7, "category": 12, "difficulty": "hard", "type": "multiple"}
