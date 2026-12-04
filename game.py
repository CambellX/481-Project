import json
import random
import secrets
import string
from flask import request
from flask_socketio import join_room, emit
import db
import time

# all running games, stored by join code
games = {}

# get a quiz's questions from the db
def load_questions(quiz_id):
    conn = db.get_conn()
    rows = conn.execute(
        "SELECT text, choices, correct_index, time_limit FROM questions WHERE quiz_id = ? ORDER BY position",
        (quiz_id,),
    ).fetchall()
    conn.close()

    questions = []
    for row in rows:
        questions.append({
            "text": row[0],
            "choices": json.loads(row[1]),
            "correct_index": row[2],
            "time_limit": row[3],
        })
    return questions

# random 6 digit code that isnt already in use
def make_code():
    while True:
        code = "".join(random.choices(string.digits, k=6))
        if code not in games:
            return code

# set up a new game and return its code and host key
def create_game(quiz_id):
    code = make_code()
    games[code] = {
        "host_key": secrets.token_urlsafe(16),
        "host_sid": None,
        "questions": load_questions(quiz_id),
        "players": {},
        "current": -1,
        "state": "lobby",
    }
    return code, games[code]["host_key"]


# list of everyones nicknames in a game
def player_names(game):
    names = []
    for player in game["players"].values():
        names.append(player["name"])
    return names

# players sorted by score, highest first
def leaderboard(game):
    board = []
    for player in game["players"].values():
        board.append({
            "name": player["name"],
            "score": player["score"],
            "gained": player.get("gained", 0),
        })
    board.sort(key=lambda p: p["score"], reverse=True)
    return board

# called from app.py so these events get attached to the server
def register(socketio):
    # moves to the next question and sends it to everyone in the game
    def send_question(code):
        game = games[code]
        game["current"] += 1

        # no questions left
        if game["current"] >= len(game["questions"]):
            game["state"] = "finished"
            socketio.emit("game_over", {"leaderboard": leaderboard(game)}, to=code)
            return

        question = game["questions"][game["current"]]
        game["state"] = "question"
        game["answers"] = {}
        game["question_start"] = time.time()

        # leaving out correct_index on purpose so players cant cheat
        socketio.emit("question", {
            "number": game["current"] + 1,
            "total": len(game["questions"]),
            "text": question["text"],
            "choices": question["choices"],
            "time_limit": question["time_limit"],
        }, to=code)

        socketio.start_background_task(question_timer, code, game["current"])

    # waits for the time limit, then ends the question
    def question_timer(code, question_index):
        game = games[code]
        socketio.sleep(game["questions"][question_index]["time_limit"])

        # only end it if it didnt already end early
        if game["state"] == "question" and game["current"] == question_index:
            end_question(code)

    # gives out points and tells everyone the right answer
    def end_question(code):
        game = games[code]
        game["state"] = "results"
        question = game["questions"][game["current"]]

        for sid, player in game["players"].items():
            player["gained"] = 0
            answer = game["answers"].get(sid)

            # faster correct answers get more points (500 to 1000)
            if answer and answer["choice"] == question["correct_index"]:
                time_taken = answer["time"] - game["question_start"]
                fraction = min(time_taken / question["time_limit"], 1)
                points = round(1000 - 500 * fraction)
                player["gained"] = points
                player["score"] += points

        socketio.emit("question_over", {
            "correct_index": question["correct_index"],
            "leaderboard": leaderboard(game),
        }, to=code)

    # host page connects and claims its game
    @socketio.on("host_join")
    def host_join(data):
        code = data.get("code")
        game = games.get(code)

        if not game or data.get("host_key") != game["host_key"]:
            emit("error_msg", "Game not found")
            return

        game["host_sid"] = request.sid
        join_room(code)
        emit("lobby_update", player_names(game))

    # player enters a code and nickname
    @socketio.on("player_join")
    def player_join(data):
        code = str(data.get("code", "")).strip()
        name = str(data.get("name", "")).strip()[:20]
        game = games.get(code)

        if not game:
            emit("join_error", "No game with that code")
            return
        if game["state"] != "lobby":
            emit("join_error", "That game already started")
            return
        if not name or name in player_names(game):
            emit("join_error", "Pick a different nickname")
            return

        game["players"][request.sid] = {"name": name, "score": 0}
        join_room(code)
        emit("joined", {"name": name, "code": code})
        emit("lobby_update", player_names(game), to=code)

    # host clicked Start
    @socketio.on("host_start")
    def host_start(data):
        code = data.get("code")
        game = games.get(code)
        if not game or request.sid != game["host_sid"] or game["state"] != "lobby":
            return

        # if the host typed a time, use it for every question
        try:
            seconds = int(data.get("time_limit"))
        except (TypeError, ValueError):
            seconds = None

        if seconds and 5 <= seconds <= 300:
            for question in game["questions"]:
                question["time_limit"] = seconds

        send_question(code)

    # host clicked next
    @socketio.on("host_next")
    def host_next(data):
        code = data.get("code")
        game = games.get(code)
        if not game or request.sid != game["host_sid"] or game["state"] != "results":
            return
        send_question(code)

    # a player picked an answer
    @socketio.on("player_answer")
    def player_answer(data):
        code = data.get("code")
        game = games.get(code)
        if not game or game["state"] != "question":
            return

        # ignore people who arent in the game or already answered
        if request.sid not in game["players"] or request.sid in game["answers"]:
            return

        game["answers"][request.sid] = {"choice": data.get("choice"), "time": time.time()}

        # let the host see how many people have answered
        socketio.emit("answer_count", {
            "count": len(game["answers"]),
            "total": len(game["players"]),
        }, to=game["host_sid"])

        # end early if everyone answered
        if len(game["answers"]) >= len(game["players"]):
            end_question(code)

    # someone closed their tab, kick from lobby
    @socketio.on("disconnect")
    def on_disconnect(*args):
        for code, game in games.items():
            if request.sid in game["players"]:
                del game["players"][request.sid]
                emit("lobby_update", player_names(game), to=code)
                break