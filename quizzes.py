from __future__ import annotations # had to add this so it runs on older python versions (3.9)
import json
import time
import uuid
import db

# helper to parse_quiz_data. ensures a question is legit.
def validate_question(question):
    # check if the input is a dict
    if not isinstance(question, dict):
        return "Malformed input"

    # check if the question's text is empty or not a string
    text = question.get('text', '')
    if not isinstance(text, str) or not text.strip():
        return "Question text is empty!"

    choices = question.get('choices', [])
    # check if the question's choices are not a list or empty
    if not isinstance(choices, list) or len(choices) == 0:
        return "Invalid choices!"

    # check if the correct index is an int and is within bounds
    correct_index = question.get('correct_index', -1)
    if not isinstance(correct_index, int) or not (0 <= correct_index < len(choices)):
        return "Invalid correct answer!"

    # check if the time limit is an integer
    time_limit = question.get('time_limit', 30)
    if not isinstance(time_limit, int):
        return "Time limit must be an integer!"
    
    return None

# check if all the quiz data is valid
def parse_quiz_data(quiz_data) -> str:
    if not str(quiz_data.get("name", "")).strip():
        return {"error": "Add a quiz name!"}

    questions = quiz_data.get("questions", [])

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
        # fetch quizzes sorted by update time
        response = conn.execute("SELECT id, title, updated_at FROM quizzes WHERE owner_id = ? ORDER BY updated_at DESC", (owner_id,),).fetchall()
    finally:
        conn.close()

    # return a list of the id, title, and update time of all the quizzes
    quizzes = []
    for quiz in response:
        quizzes.append(
            {
                "id": quiz[0],
                "title": quiz[1],
                "updated_at": quiz[2]
            })
        
    return quizzes

# obtains a single quiz from the db
def get_quiz(owner_id: str, quiz_id: str) -> dict | None:
    conn = db.get_conn()

    try:
        # select the quiz's id, title, and update time 
        quiz = conn.execute("SELECT id, title, updated_at FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, owner_id),).fetchone()
        if not quiz:
            return None

        # obtain the questions that are tied to the quiz_id
        questions = conn.execute("SELECT text, choices, correct_index, time_limit FROM questions WHERE quiz_id = ? ORDER BY position", (quiz_id,),).fetchall()

    finally:
        conn.close()

    response_json = {
        "id": quiz[0],
        "title": quiz[1],
        "updated_at": quiz[2],
        "questions": []
    }

    # loop through the questions and the fetched data to the output
    for question in questions:
        response_json["questions"].append(
            {
                "text": question[0],
                "choices": json.loads(question[1]), # choices is json but fetching it returns a string
                "correct_index": question[2],
                "time_limit": question[3]
            }
        )
    return response_json

def update_quiz(owner_id: str, quiz_id: str, name: str, questions: list) -> bool:
    conn = db.get_conn()
    try:
        # Check if the quiz exists
        exists = conn.execute("SELECT 1 FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, owner_id)).fetchone()
        
        if not exists:
            return False

        # update the title of the quiz and set the updated_at
        conn.execute(
            "UPDATE quizzes SET title = ?, updated_at = ? WHERE id = ?",
            (name, int(time.time()), quiz_id),
        )
        # delete the questions of the quiz_id
        conn.execute("DELETE FROM questions WHERE quiz_id = ?", (quiz_id,))

        # iterate through the questions and insert them into the DB.
        for i, question  in enumerate(questions):
            conn.execute(
                "INSERT INTO questions (quiz_id, position, text, choices, correct_index, time_limit) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (quiz_id, i, question["text"], json.dumps(question["choices"]), question["correct_index"], question.get("time_limit", 30)),
            )
        conn.commit()
        
    except Exception:
        conn.rollback()
        return False
    
    finally:
        conn.close()
    return True
    
