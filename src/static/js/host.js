const socket = io();

// tell the server this page is the host
socket.on("connect", () => {
    socket.emit("host_join", { code: GAME_CODE });
});

// redraw the player list whenever someone joins or leaves
socket.on("lobby_update", (names) => {
    document.querySelector("#count").textContent = names.length;

    const list = document.querySelector("#players");
    list.innerHTML = "";
    for (const name of names) {
        const li = document.createElement("li");
        li.textContent = name;
        list.appendChild(li);
    }

    // only allow starting once someone has joined
    document.querySelector("#start").disabled = names.length === 0;
});

socket.on("error_msg", (msg) => {
    alert(msg);
});

let countdown = null;

// fills a list with the first "count" players from the leaderboard
function showLeaderboard(listId, board, count) {
    const list = document.getElementById(listId);
    list.innerHTML = "";
    for (const player of board.slice(0, count)) {
        const li = document.createElement("li");
        li.textContent = `${player.name} - ${player.score} pts`;
        list.appendChild(li);
    }
}

// shows one screen and hides the others
function showScreen(id) {
    for (const screen of ["lobby-screen", "question-screen", "end-screen"]) {
        document.getElementById(screen).hidden = (screen !== id);
    }
}

document.querySelector("#start").addEventListener("click", () => {
    socket.emit("host_start", {
        code: GAME_CODE,
        time_limit: document.querySelector("#time-override").value,
    });
});

document.querySelector("#next").addEventListener("click", () => {
    socket.emit("host_next", { code: GAME_CODE });
});

// a new question started
socket.on("question", (q) => {
    showScreen("question-screen");
    document.querySelector("#q-number").textContent = q.number;
    document.querySelector("#q-total").textContent = q.total;
    document.querySelector("#q-text").textContent = q.text;
    document.querySelector("#answered").textContent = 0;
    document.querySelector("#next").hidden = true;
    document.querySelector("#leaderboard-box").hidden = true;

    const list = document.querySelector("#q-choices");
    list.innerHTML = "";
    for (const choice of q.choices) {
        const li = document.createElement("li");
        li.textContent = choice;
        list.appendChild(li);
    }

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

socket.on("answer_count", (data) => {
    document.querySelector("#answered").textContent = `${data.count} / ${data.total}`;
});

// time's up or everyone answered, show the right answer
socket.on("question_over", (data) => {
    clearInterval(countdown);
    document.querySelector("#timer").textContent = 0;

    const choices = document.querySelectorAll("#q-choices li");
    choices[data.correct_index].textContent += " ✓";
    choices[data.correct_index].style.fontWeight = "bold";

    showLeaderboard("leaderboard", data.leaderboard, 5);
    document.querySelector("#leaderboard-box").hidden = false;

    document.querySelector("#next").hidden = false;
});

socket.on("game_over", (data) => {
    showScreen("end-screen");
    showLeaderboard("podium", data.leaderboard, 3);
});

// qr code that opens the join page with the code already filled in
new QRCode(document.querySelector("#qr"), {
    text: `${JOIN_URL}?code=${GAME_CODE}`,
    width: 160,
    height: 160,
});