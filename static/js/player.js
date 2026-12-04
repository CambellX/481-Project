const socket = io();
let gameCode = null;
let myName = null;
let myChoice = null;
let countdown = null;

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

    for (const button of document.querySelectorAll("#choices button")) {
        button.disabled = true;
    }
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
    showScreen("end-screen");
    const me = findMe(data.leaderboard);
    if (me) {
        document.querySelector("#final-rank").textContent =
            `You finished #${me.rank} with ${me.player.score} points!`;
    }
});