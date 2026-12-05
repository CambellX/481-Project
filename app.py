from flask import Flask, render_template, request, make_response, redirect
import jwt
import hashlib
import secrets
import time
import uuid
from functools import wraps
import re
import db
import quizzes
import open_trivia
from flask_socketio import SocketIO
import game
import socket

# This logs you out every time the server resets cuz new secret
SECRET = secrets.token_urlsafe(32)
ALGO = "HS256"

#taken from https://regex101.com/library/SOgUIV
EMAIL_REGEX = r"^((?!\.)[\w\-_.]*[^.])(@\w+)(\.\w+(\.\w+)?[^.\W])$"

app = Flask(__name__, template_folder="templates", static_folder="static")
socketio = SocketIO(app)
game.register(socketio)

# function to determine if a user is logged in. return their user id if so
def login_required(f):
    @wraps(f)
    # syntax guide: https://stackoverflow.com/questions/66226779/how-to-create-a-login-required-function
    def wrapper(*args, **kwargs):
        token = request.cookies.get("token")
        if not token: 
            return redirect("/login")

        try:
            decoded_token = jwt.decode(token, SECRET, algorithms=[ALGO])

        except Exception as e:
            response = redirect("/login")
            response.delete_cookie("token")
            return response

        return f(decoded_token["sub"], *args, **kwargs)
    return wrapper

# Gets the currently logged in user. Used to get the current user performing actions
# and for a top nav bar later to display ur username.
def getLoggedInUser():
    token = request.cookies.get("token")

    if not token:
        return None

    try:
        decoded_token = jwt.decode(token, SECRET, algorithms=[ALGO])
    except Exception as e:
        return None

    conn = db.get_conn()
    # get the user via their id
    user = conn.execute("SELECT id, username FROM users WHERE id = ?", (decoded_token['sub'],)).fetchone()
    conn.close()

    if not user: return None

    return {"id": user[0], "username": user[1]}

# finds this computers address on the wifi so other devices can connect
def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # doesnt actually send anything
        return s.getsockname()[0]
    except Exception:
        return "localhost"
    finally:
        s.close()

#https://flask.palletsprojects.com/en/stable/templating/
@app.context_processor
def inject_user():
    return {"current_user": getLoggedInUser}

@app.route('/', methods=['GET'])
def index():
    return redirect('/dashboard')
    

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    username = request.form['username']
    password = request.form['password']

    # hash password
    password_digest = hashlib.sha256(password.encode('utf-8')).hexdigest()

    # fetch the user
    conn = db.get_conn()
    cursor = conn.cursor()
    user = cursor.execute(f"SELECT * FROM users WHERE username = ? AND password = ?", (username, password_digest)).fetchone()

    if not user:
        conn.close()
        return render_template('login.html', message='Invalid username or password')

    # make the jwt token
    time_now = int(time.time())
    payload = {
        "sub": user[0], #user[0] is the id
        "iat": time_now,
        "exp": time_now + (30 * 60) # expire in 30 min
    }

    token = jwt.encode(payload, SECRET, algorithm=ALGO)

    # attachj cookie to response
    response = make_response(redirect("/dashboard"))
    response.set_cookie("token", token, httponly=True, secure=False, samesite="Lax", max_age=3600) #if secure is true then localhost testing is cooked

    conn.close()
    return response

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')

    # get all the values, ensure everything is a string so no shenanigans can happen
    username = str(request.form['username']).strip()
    email = str(request.form['email']).strip()
    password = str(request.form['password'])

    # check if username exists, email exists, and pass not too short
    if not username or len(password) < 6 or not email:
        return render_template('register.html', message="Fill in all fields and Make password 6+ chars")

    if not re.match(EMAIL_REGEX, email):
        return render_template('register.html', message='Enter a valid email')
    # get db
    conn = db.get_conn()
    cursor = conn.cursor()

    # try inserting the new user in
    try:
        cursor.execute(f"INSERT INTO users (id, username, email, password, created_at) VALUES(?, ?, ?, ?, ?)", 
    (
        str(uuid.uuid4()), # new user id
        username,
        email,
        hashlib.sha256(password.encode('utf-8')).hexdigest(), # password digest
        int(time.time()) #time now
    ))
        conn.commit()

    # error = user taken
    except Exception as e:
        conn.close()
        return render_template('register.html', message='Username already taken')

    return redirect('/login')

@app.route("/api/logout", methods=['GET'])
def logout():
    response = redirect('/login')
    response.delete_cookie("token")
    return response

# dashboard will show all of your quizzes. Later add an href to the quizzes
@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard(user_id: str):
    return render_template("dashboard.html", my_quizzes=quizzes.show_quizzes(user_id))

# create a quiz, let the api handle everything else
@app.route('/create_quiz', methods=['GET'])
@login_required
def create_quiz(user_id: str):
    return render_template("create_quiz.html", quiz=None)

@app.route('/import_trivia', methods=['GET'])
@login_required
def import_trivia(user_id: str):
    return render_template('import_trivia.html')

# creates a quiz, relies on quizzes.py to handle most of the functionality.
@app.route('/api/create_quiz', methods=['POST'])
@login_required
def create_quiz_api(user_id: str):
    quiz_data = request.get_json()
    # parse_quiz_data only returns something when an error happens
    error = quizzes.parse_quiz_data(quiz_data)
    if error:
        return error

    quiz_id = quizzes.create_quiz(user_id, quiz_data["name"], quiz_data["questions"])
    return {"id": quiz_id}

# edits a quiz, need to fix this later since we got a mismatch 100% and its not that important rn
@app.route('/my_quizzes/edit/<quiz_id>', methods=['GET'])
@login_required
def edit_quiz(user_id: str, quiz_id: str):
    # check if the quiz exists
    quiz = quizzes.get_quiz(user_id, quiz_id)
    if not quiz: 
        return redirect("/dashboard")

    # return the quiz and let the clientside do everything else
    return render_template("create_quiz.html", quiz=quiz)

# edit a quiz. Takes an input dict (the same as create_quiz)
@app.route('/api/edit_quiz/<quiz_id>', methods=['POST'])
@login_required
def edit_quiz_api(user_id: str, quiz_id: str):
    # get the input body
    quiz_data = request.get_json()

    # check if the input is valid
    error = quizzes.parse_quiz_data(quiz_data)
    if error:
        return error

    # call update_quiz to edit the quiz.
    name = str(quiz_data["name"]).strip()
    if not quizzes.update_quiz(user_id, quiz_id, name, quiz_data["questions"]):
        return {"error": "Quiz not found"}

    return {"id": quiz_id}

@app.route('/api/delete_quiz/<quiz_id>', methods=["POST"]) 
@login_required
def delete_quiz(user_id: str, quiz_id: str):
    conn = db.get_conn()
    # pragma enables cascade to work. read db.py for more info
    conn.execute("PRAGMA foreign_keys = ON")
    response = conn.execute("DELETE FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, user_id))
    conn.commit()
    conn.close()

    if not response.rowcount:
        return {"Error": "Failed to delete quiz"}

    return {"Result": "Quiz has been deleted"}

# api to get all available categories
@app.route('/api/fetch_trivia_categories', methods=['GET'])
@login_required
def fetch_trivia_categories(user_id):
    categories = open_trivia.get_open_trivia_categories()
    return categories

@app.route('/api/fetch_trivia_questions', methods=['POST'])
@login_required
def fetch_trivia_questions(user_id):
    input_json = request.get_json()

    # validator only returns something if an error occured
    error = open_trivia.validate_trivia_parameters(input_json)
    # so if the error exists then something bad happened
    if error: 
        return {"error": error}

    num_questions = input_json.get('num_questions', 10)
    category = input_json.get('category')
    difficulty = input_json.get('difficulty')
    question_type = input_json.get('type')

    # fetch opentrivia for the questions (they also rate limit if ur too fast)
    questions = open_trivia.fetch_trivia_question(num_questions, category, difficulty, question_type)
    return {"questions": questions}

# shows all quizzes that a user owns
@app.route("/my_quizzes", methods=["GET"])
@login_required
def my_quizzes(user_id: str):
    return render_template("my_quizzes.html", quizzes=quizzes.show_quizzes(user_id))

# shows a specific quiz given a quiz_id
@app.route("/my_quizzes/view/<quiz_id>", methods=["GET"])
@login_required
def view_quiz(user_id: str, quiz_id: str):
    # obtain the quiz
    quiz = quizzes.get_quiz(user_id, quiz_id)
    if not quiz:
        return redirect("/my_quizzes")

    # render it, rest should be taken care of in jinja
    return render_template("view_quiz.html", quiz=quiz)

# page where the user picks which of their quizzes to host
@app.route('/host', methods=['GET'])
@login_required
def host_pick(user_id: str):
    return render_template('host_pick.html', quizzes=quizzes.show_quizzes(user_id))

# starts a live game for one of the users quizzes
@app.route('/host/<quiz_id>', methods=['GET'])
@login_required
def host_game(user_id: str, quiz_id: str):
    conn = db.get_conn()
    quiz = conn.execute(
        "SELECT title FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, user_id)
    ).fetchone()
    conn.close()

    if not quiz:
        return redirect('/host')

    code, host_key = game.create_game(quiz_id, quiz[0])

    # host key goes in a cookie js cant read, then send them to the game page
    response = redirect(f'/game/{code}')
    response.set_cookie(f"host_{code}", host_key, httponly=True, samesite="Lax")
    return response

# the hosts game page, refreshing this keeps the same game going
@app.route('/game/<code>', methods=['GET'])
@login_required
def host_page(user_id: str, code: str):
    current_game = game.games.get(code)
    if not current_game or request.cookies.get(f"host_{code}") != current_game["host_key"]:
        return redirect('/host')
    # if the host opened the site on localhost, show the wifi address instead
    address = request.host
    if address.startswith("localhost") or address.startswith("127.0.0.1"):
        address = f"{get_local_ip()}:3000"
    join_url = f"{request.scheme}://{address}/join"

    return render_template('host.html', title=current_game["title"], code=code, join_url=join_url)

# page where players join a game, no account needed
@app.route('/join', methods=['GET'])
def join_page():
    return render_template('join.html')


if __name__ == "__main__":
    db.setup_db()
    socketio.run(app, host="0.0.0.0", port=3000, allow_unsafe_werkzeug=True)
