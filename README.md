# Quizzle

A real-time multiplayer quiz game inspired by Kahoot. Hosts create quizzes or import them from Open Trivia DB, start a live game, and players join with a 6-digit code and a nickname. Players don't need an account.

**Group 3:** Marcos Vasquez, Cambell Xiao, Aidan Messmer

## Tech Stack
Python, Flask, Flask-SocketIO, SQLite, JWT, HTML/CSS/JS, Open Trivia DB

## Setup
Requires Python 3.9+.

```bash
git clone https://github.com/CambellX/481-project.git
cd 481-project
pip install -r requirements.txt
python app.py
```

Then open http://localhost:3000.

Otherwise, 

```
git clone https://github.com/CambellX/481-project.git
docker build -t app 481-project
docker run -p 3000:3000 app
```

## How to Use

### Create a quiz
1. Register an account and log in.
2. Click **Create Quiz**, add a title and questions (4 choices, correct answer, time limit).
3. Or use **Import Trivia** to pull questions from Open Trivia DB.
4. Saved quizzes show up under **My Quizzes**, where you can view, edit, or delete them.

### Host a game
1. Click **Host** and pick a quiz.
2. Share the join code or QR code with players.
3. Click **Start** once everyone is in the lobby.

### Join a game
1. Go to `/join` or scan the QR code.
2. Enter the code and a nickname.
3. Answer before time runs out. Faster correct answers get more points.

A leaderboard shows after each question, and the game ends with a top 3 podium.

To join from a phone, it needs to be on the same Wi-Fi as the computer running the server. To test on one computer, open `/join` in an incognito window.

## Project Structure
```
app.py           routes and auth
game.py          live game logic
db.py            database setup
quizzes.py       quiz create/edit/delete
open_trivia.py   trivia importing
templates/       HTML pages
static/          CSS and JS
```
