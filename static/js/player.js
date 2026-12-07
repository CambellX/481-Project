const socket = io();
let gameCode = null;
let myName = null;
let myChoice = null;
let countdown = null;
let currentChoices = [];

// sessionStorage keeps the game for this tab even after a refresh
function saveSession(code, playerId) {
    sessionStorage.setItem("quizSession", JSON.stringify({ code: code, player_id: playerId }));
}

function clearSession() {
    sessionStorage.removeItem("quizSession");
}

// if this tab was already in a game, try to get back into it
socket.on("connect", () => {
    const saved = sessionStorage.getItem("quizSession");
    if (saved) {
        socket.emit("player_rejoin", JSON.parse(saved));
    }
});

// the game is gone (server restarted or it ended), go back to the join screen
socket.on("rejoin_failed", () => {
    clearSession();
    showScreen("join-screen");
});

// shows one screen and hides the others
function showScreen(id) {
    for (const screen of ["join-screen", "lobby-screen", "question-screen", "result-screen", "end-screen"]) {
        document.getElementById(screen).hidden = (screen !== id);
    }
}

// finds this players spot on the leaderboard
function findMe(board) {
    for (let i = 0; i < board.length; i++) {
        if (board[i].name === myName) {
            return { player: board[i], rank: i + 1 };
        }
    }
    return null;
}

// send the code and nickname to the server
document.querySelector("#join").addEventListener("click", () => {
    socket.emit("player_join", {
        code: document.querySelector("#code").value,
        name: document.querySelector("#name").value,
    });
});

socket.on("join_error", (msg) => {
    document.querySelector("#error").textContent = msg;
});

// joined successfully, switch to the waiting screen
socket.on("joined", (data) => {
    gameCode = data.code;
    myName = data.name;
    saveSession(data.code, data.player_id);
    document.querySelector("#my-name").textContent = data.name;
    showScreen("lobby-screen");
});

// show everyone who's in the game
socket.on("lobby_update", (names) => {
    const list = document.querySelector("#players");
    list.innerHTML = "";
    for (const name of names) {
        const li = document.createElement("li");
        li.textContent = name;
        list.appendChild(li);
    }
});

// a new question started, show the answer buttons
socket.on("question", (q) => {
    myChoice = null;
    currentChoices = q.choices;
    showScreen("question-screen");
    document.querySelector("#q-number").textContent = q.number;
    document.querySelector("#q-total").textContent = q.total;
    document.querySelector("#q-text").textContent = q.text;
    document.querySelector("#status").textContent = "";

    const choicesDiv = document.querySelector("#choices");
    choicesDiv.innerHTML = "";
    q.choices.forEach((choice, index) => {
        const button = document.createElement("button");
        button.textContent = choice;
        button.addEventListener("click", () => pickAnswer(index));
        choicesDiv.appendChild(button);
    });

    // count down every second
    let timeLeft = q.time_limit;
    document.querySelector("#timer").textContent = timeLeft;
    clearInterval(countdown);
    countdown = setInterval(() => {
        timeLeft--;
        document.querySelector("#timer").textContent = Math.max(timeLeft, 0);
        if (timeLeft <= 0) {
            clearInterval(countdown);
        }
    }, 1000);
});

// send the answer and lock the buttons
function pickAnswer(index) {
    myChoice = index;
    socket.emit("player_answer", { code: gameCode, choice: index });

    document.querySelectorAll("#choices button").forEach((b, i) => {
        b.disabled = true;
        if (i === index) b.classList.add("picked");
    });
    document.querySelector("#status").textContent = "Answer locked in!";
}

// times up, show if they got it right
socket.on("question_over", (data) => {
    clearInterval(countdown);

    let message;
    if (myChoice === null) {
        message = "Time's up!";
    } else if (myChoice === data.correct_index) {
        message = "Correct!";
    } else {
        message = "Wrong!";
    }

    document.querySelector("#result").textContent = message;
    document.querySelector("#correct-answer").textContent =
        `Correct answer: ${currentChoices[data.correct_index]}`;

    const me = findMe(data.leaderboard);
    if (me) {
        document.querySelector("#points").textContent =
            `+${me.player.gained} points. Total: ${me.player.score} (#${me.rank} of ${data.leaderboard.length})`;
    }

    const list = document.querySelector("#top-five");
    list.innerHTML = "";
    for (const player of data.leaderboard.slice(0, 5)) {
        const li = document.createElement("li");
        li.textContent = `${player.name} - ${player.score} pts`;
        if (player.name === myName) {
            li.style.fontWeight = "bold";
        }
        list.appendChild(li);
    }

    showScreen("result-screen");
});

socket.on("game_over", (data) => {
    clearSession();
    showScreen("end-screen");
    const me = findMe(data.leaderboard);
    if (me) {
        document.querySelector("#final-rank").textContent =
            `You finished #${me.rank} with ${me.player.score} points!`;
    }
});

// if the link had a code in it (from the qr code), fill it in
const codeFromLink = new URLSearchParams(window.location.search).get("code");
if (codeFromLink) {
    document.querySelector("#code").value = codeFromLink;
}
