const socket = io();

// tell the server this page is the host
socket.on("connect", () => {
    socket.emit("host_join", { code: GAME_CODE, host_key: HOST_KEY });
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