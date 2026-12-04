const socket = io();
let gameCode = null;
let myChoice = null;
let countdown = null;

// shows one screen and hides the others
function showScreen(id) {
    for (const screen of ["join-screen", "lobby-screen", "question-screen", "result-screen", "end-screen"]) {
        document.getElementById(screen).hidden = (screen !== id);
    }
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
    showScreen("result-screen");
});

socket.on("game_over", () => {
    showScreen("end-screen");
});