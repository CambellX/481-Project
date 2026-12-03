import json
import time
import uuid
import db

# helper to parse_quiz_data. ensures a question is legit.
# surely theres a better way to do this
def validate_question(question):
    # check if the input is a dict
    if not isinstance(question, dict):
        return "Malformed input"

    # check if the question's text is empty or not a string
    if not isinstance(question["text"], str) or not question["text"].strip():
        return "Question text is empty!"

    # check if the question's choices are not a list or empty
    if not isinstance(question["choices"], list) or len(question["choices"]) == 0:
        return "Invalid choices!"

    # check if the correct index is an int and is within bounds
    if not isinstance(question["correct_index"], int) or not (0 <= question["correct_index"] < len(question["choices"])):
        return "Invalid correct answer!"

    # check if the time limit is an integer
    if not isinstance(question["time_limit"], int):
        return "Time limit must be an integer!"

# check if all the quiz data is valid
def parse_quiz_data(quiz_data) -> str:
    if not quiz_data["name"]: return {"error": "Add a quiz name!"}

    questions = quiz_data["questions"]

    if not questions:
        return {"error": "Can't submit empty quiz!"}

    # iterate through the questions and check the validity of each one
    for question in questions:
        try:
            resp = validate_question(question)
        except Exception as e:
            print(question)
            return {"error": f"An error has occured!"}
        if (resp): return {"error": f"${resp}"}

# insert a quiz into the db
def create_quiz(owner_id: str, name: str, questions: list) -> str:
    # make random uuid
    quiz_id = str(uuid.uuid4())

    conn = db.get_conn()
    try:
        # insert the quiz
        conn.execute("INSERT INTO quizzes (id, owner_id, title, updated_at) VALUES (?, ?, ?, ?)", (quiz_id, owner_id, name, int(time.time())))

        # insert the questions (quiz_id ties the questions back to its quiz)
        for i, question  in enumerate(questions):
            conn.execute(
                "INSERT INTO questions (quiz_id, position, text, choices, correct_index, time_limit) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (quiz_id, i, question["text"], json.dumps(question["choices"]), question["correct_index"], question["time_limit"]),
            )
        conn.commit()

    except Exception as e:
        conn.rollback()
        # change this later
        raise RuntimeError(e)
    
    finally:
        conn.close()

    return quiz_id

# return an array of the id and titles of all the quizzes a user owns
def show_quizzes(owner_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        fetched_quizzes = conn.execute("SELECT id, title FROM quizzes WHERE owner_id = ? ORDER BY updated_at DESC", (owner_id,)).fetchall()
    finally: conn.close()

    # fetchall returns an array so iterate through it
    return [{"id": quiz[0], "title": quiz[1]} for quiz in fetched_quizzes]
