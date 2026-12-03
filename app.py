from flask import Flask, render_template, request, make_response, redirect
import requests
import jwt
import hashlib
import secrets
import time
import uuid
from functools import wraps
import re
import db
import quizzes

# This logs you out every time the server resets cuz new secret
SECRET = secrets.token_urlsafe(32)
ALGO = "HS256"

#taken from https://regex101.com/library/SOgUIV
EMAIL_REGEX = r"^((?!\.)[\w\-_.]*[^.])(@\w+)(\.\w+(\.\w+)?[^.\W])$"

OPEN_TRIVIA_URL = "https://opentdb.com/api_config.php"

app = Flask(__name__, template_folder="templates", static_folder="static")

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
    user = conn.execute("SELECT id, username FROM users WHERE id = ?", (decoded_token,)).fetchone()
    conn.close()

    if not user: return None

    return {"id": user[0], "username": user[1]}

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
    return render_template("create_quiz.html")

# creates a quiz, relies on quizzes.py to handle most of the functionality.
@app.route('/api/create_quiz', methods=['POST'])
@login_required
def create_quiz_api(user_id: str):
    quiz_data = request.get_json()

    name = str(quiz_data["name"]).strip()
    if not name:
        return {"Error": "Add a quiz name!"}

    if not quiz_data["questions"] or len(quiz_data["questions"]) == 0:
        return {"Error: Can't submit empty quiz!"}

    # parse_quiz_data only returns something when an error happens
    error = quizzes.parse_quiz_data(quiz_data)
    if error:
        return {"Error": error}

    quiz_id = quizzes.create_quiz(user_id, name, quiz_data["questions"])
    return {"id": quiz_id}

# edits a quiz, need to fix this later since we got a mismatch 100% and its not that important rn
@app.route('/edit/<quiz_id>', methods=['GET', 'POST'])
@login_required
def edit_quiz(user_id: str, quiz_id: str):
    conn = db.get_conn()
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

    conn = db.get_conn()
    cursor = conn.cursor()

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
    

# @app.route('/api/fetch_trivia', methods=['POST'])
# @login_required
# def fetch_trivia(user_id, quiz_id):


if __name__ == "__main__":
    db.setup_db()
    app.run(host="0.0.0.0", port=3000)

