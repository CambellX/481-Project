from flask import Flask, render_template, request, make_response, redirect
import requests
import jwt
import hashlib
import secrets
import sqlite3
import time
import uuid
from functools import wraps
import re
import requests

# auth secret stuff
SECRET = secrets.token_urlsafe(32)
ALGO = "HS256"

#taken from https://regex101.com/library/SOgUIV
EMAIL_REGEX = r"^((?!\.)[\w\-_.]*[^.])(@\w+)(\.\w+(\.\w+)?[^.\W])$"

DATABASE_URL = "database.db"

OPEN_TRIVIA_URL = "https://opentdb.com/api_config.php"
app = Flask(__name__, template_folder="templates", static_folder="static")

def setup_db():
    connector = sqlite3.connect(DATABASE_URL)
    cursor = connector.cursor()

    cursor.execute(f"""CREATE TABLE IF NOT EXISTS users(
    id TEXT PRIMARY KEY NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    created_at TEXT NOT NULL
    );
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS quizzes(
    id TEXT PRIMARY KEY NOT NULL UNIQUE,
    owner_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    updated_at TEXT NOT NULL
    )""")

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS questions(
    quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    text TEXT NOT NULL,
    choices TEXT NOT NULL,
    correct_index INTEGER NOT NULL,
    time_limit INTEGER NOT NULL
    )
    """)

    connector.commit()
    connector.close()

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

            

@app.route('/', methods=['GET'])
def index():
    if request.method == 'GET':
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
    conn = sqlite3.connect(DATABASE_URL)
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
    
    username = str(request.form['username']).strip()
    email = str(request.form['email']).strip()
    password = str(request.form['password'])

    if not username or len(password) < 6 or not email:
        return render_template('register.html', message="Fill in all fields and Make password 6+ chars")

    if not re.match(EMAIL_REGEX, email):
        return render_template('register.html', message='Enter a valid email')
    # get db
    conn = sqlite3.connect(DATABASE_URL)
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

@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard(user_id):
    return render_template("dashboard.html")

# TODO:
# every input should come in via json()
# front-end should auto parse the input into json
# make sure validate all the inputs and stuff
@app.route('/create_quiz', methods=['GET', 'POST'])
@login_required
def create_quiz(user_id):
    if request.method == 'GET':
        return render_template("create_quiz.html")

    # TODO finish this later

@app.route('/edit/<quiz_id>', methods=['GET', 'POST'])
@login_required
def edit_quiz(user_id, quiz_id):
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()

    # get the current quiz
    quiz = cursor.execute(
        "SELECT * FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, user_id)
    ).fetchone()

    # if it doesnt exist then leave
    if not quiz:
        conn.close()
        return redirect("/dashboard")

    # returns an array
    if request.method == 'GET':
        questions = cursor.execute(
            "SELECT * FROM questions WHERE quiz_id = ? ORDER BY position", (quiz_id,)
        ).fetchall()
        conn.close()
        return render_template('edit_quiz.html', quiz=quiz, questions=questions)

    # do the rest later
    data = request.get_json()

@app.route('/api/delete_quiz/<quiz_id>', methods=["POST"]) 
@login_required
def delete_quiz(user_id, quiz_id):
    conn = sqlite3.connect(DATABASE_URL)
    conn.execute("PRAGMA foreign_keys = ON")
    response = conn.execute("DELETE FROM quizzes WHERE id = ? AND owner_id = ?", (quiz_id, user_id))
    conn.commit()
    conn.close()

    if not response.rowcount:
        return "Failed to delete quiz"

    return "Quiz has been deleted"
    

# @app.route('/api/fetch_trivia', methods=['POST'])
# @login_required
# def fetch_trivia(user_id, quiz_id):


if __name__ == "__main__":
    setup_db()
    app.run(host="0.0.0.0", port=3000)

