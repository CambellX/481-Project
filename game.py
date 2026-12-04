import json
import random
import secrets
import string
from flask import request
from flask_socketio import join_room, emit
import db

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


# called from app.py so these events get attached to the server
def register(socketio):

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
        emit("joined", {"name": name})
        emit("lobby_update", player_names(game), to=code)

    # someone closed their tab, kick from lobby
    @socketio.on("disconnect")
    def on_disconnect(*args):
        for code, game in games.items():
            if request.sid in game["players"]:
                del game["players"][request.sid]
                emit("lobby_update", player_names(game), to=code)
                break