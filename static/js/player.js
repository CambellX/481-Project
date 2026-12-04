const socket = io();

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
    document.querySelector("#my-name").textContent = data.name;
    document.querySelector("#join-screen").hidden = true;
    document.querySelector("#lobby-screen").hidden = false;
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