import datetime
from flask import Flask, render_template, request, make_response, redirect
import requests
import jwt
import hashlib
import secrets
import sqlite3
import uuid
from functools import wraps
import re

# auth secret stuff
SECRET = secrets.token_urlsafe(32)
ALGO = "HS256"

#taken from https://regex101.com/library/SOgUIV
EMAIL_REGEX = r"^((?!\.)[\w\-_.]*[^.])(@\w+)(\.\w+(\.\w+)?[^.\W])$"

app = Flask(__name__, template_folder="templates", static_folder="static")

def setup_DB():
    connector = sqlite3.connect("database.db")
    cursor = connector.cursor()

    cursor.execute(f"""CREATE TABLE IF NOT EXISTS users(
    ID TEXt PRIMARY KEY NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    created_at TEXT NOT NULL
    );
    """)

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
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    user = cursor.execute(f"SELECT * FROM users WHERE username = ? AND password = ?", (username, password_digest)).fetchone()

    if not user:
        return render_template('login.html', message='Invalid username or password')

    # make the jwt token
    time = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": user[0], #user[0] is the id
        "iat": time,
        "exp": time + datetime.timedelta(minutes=30) # expire in 30 min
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
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    # try inserting the new user in
    try:
        cursor.execute(f"INSERT INTO users (id, username, email, password, created_at) VALUES(?, ?, ?, ?, ?)", 
    (
        str(uuid.uuid4()), # new user id
        username,
        email,
        hashlib.sha256(password.encode('utf-8')).hexdigest(), # password digest
        datetime.datetime.now(datetime.timezone.utc) #time now
    ))
        conn.commit()


    except sqlite3.IntegrityError:
        return render_template('register.html', message='Username already taken')

    return redirect('/login')

@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard(user_id):
    return render_template("dashboard.html")

if __name__ == "__main__":
    setup_DB()
    app.run(host="0.0.0.0", port=3000)