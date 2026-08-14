/* LUFFY ✘ Premium Tic Tac Toe Mini App */
(function () {
  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {
    tg.ready();
    tg.expand();
    try {
      tg.setHeaderColor("#0b0f1a");
      tg.setBackgroundColor("#0b0f1a");
    } catch (e) {}
  }

  const params = new URLSearchParams(location.search);
  const roomId = params.get("room") || "";
  const apiBase = (params.get("api") || "").replace(/\/$/, "") || guessApi();

  function guessApi() {
    // Same origin /api when served together
    return location.origin;
  }

  const el = {
    board: document.getElementById("board"),
    turn: document.getElementById("turnText"),
    badge: document.getElementById("statusBadge"),
    p1Name: document.getElementById("p1Name"),
    p2Name: document.getElementById("p2Name"),
    p1Box: document.getElementById("p1Box"),
    p2Box: document.getElementById("p2Box"),
    toast: document.getElementById("toast"),
    quit: document.getElementById("btnQuit"),
    rematch: document.getElementById("btnRematch"),
  };

  let me = null;
  let state = null;
  let pollTimer = null;

  function toast(msg) {
    el.toast.textContent = msg;
    el.toast.classList.add("show");
    setTimeout(() => el.toast.classList.remove("show"), 2200);
  }

  function userFromTg() {
    const u = tg && tg.initDataUnsafe && tg.initDataUnsafe.user;
    if (u) return { id: u.id, name: u.first_name || "Player" };
    // Dev fallback
    const dev = params.get("uid");
    return { id: dev ? Number(dev) : 0, name: params.get("name") || "Guest" };
  }

  me = userFromTg();

  function symbolFor(uid) {
    if (!state) return "";
    if (uid === state.p1) return "X";
    if (uid === state.p2) return "O";
    return "";
  }

  function render() {
    if (!state) return;
    el.p1Name.textContent = state.p1_name || "Player 1";
    el.p2Name.textContent = state.p2_name || "Player 2";
    el.badge.textContent = state.status === "finished" ? "Finished" : "Live";

    const turnUid = state.turn;
    el.p1Box.classList.toggle("active", turnUid === state.p1 && state.status === "playing");
    el.p2Box.classList.toggle("active", turnUid === state.p2 && state.status === "playing");

    if (state.status === "finished") {
      if (state.winner === 0) el.turn.textContent = "Draw — nice match!";
      else if (state.winner === me.id) el.turn.textContent = "You won! 🏆";
      else el.turn.textContent = (state.winner_name || "Opponent") + " won!";
      el.rematch.style.display = "block";
    } else if (turnUid === me.id) {
      el.turn.textContent = "Your turn";
    } else {
      el.turn.textContent = "Opponent's turn…";
    }

    const wins = new Set(state.win_line || []);
    el.board.innerHTML = "";
    for (let i = 0; i < 9; i++) {
      const v = state.board[i];
      const btn = document.createElement("button");
      btn.className = "cell";
      if (v === "X") btn.classList.add("x");
      if (v === "O") btn.classList.add("o");
      if (wins.has(i)) btn.classList.add("win");
      btn.textContent = v === "X" ? "❌" : v === "O" ? "⭕" : "";
      btn.disabled =
        state.status !== "playing" ||
        state.turn !== me.id ||
        v !== "";
      btn.onclick = () => move(i);
      el.board.appendChild(btn);
    }
  }

  async function api(path, opts) {
    const url = apiBase + path;
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts && opts.headers) },
      ...opts,
    });
    if (!res.ok) {
      const t = await res.text();
      throw new Error(t || res.statusText);
    }
    return res.json();
  }

  async function refresh() {
    if (!roomId) {
      el.turn.textContent = "Missing room id";
      el.badge.textContent = "Error";
      return;
    }
    try {
      state = await api("/api/ttt/state?room=" + encodeURIComponent(roomId));
      render();
    } catch (e) {
      el.badge.textContent = "Offline";
      el.turn.textContent = "Can't reach game server";
      console.error(e);
    }
  }

  async function move(idx) {
    try {
      state = await api("/api/ttt/move", {
        method: "POST",
        body: JSON.stringify({
          room: roomId,
          user_id: me.id,
          cell: idx,
        }),
      });
      render();
      if (tg && tg.HapticFeedback) {
        try { tg.HapticFeedback.impactOccurred("light"); } catch (e) {}
      }
    } catch (e) {
      toast(e.message || "Move failed");
    }
  }

  el.quit.onclick = () => {
    if (tg) tg.close();
    else window.close();
  };

  el.rematch.onclick = async () => {
    try {
      state = await api("/api/ttt/rematch", {
        method: "POST",
        body: JSON.stringify({ room: roomId, user_id: me.id }),
      });
      el.rematch.style.display = "none";
      render();
    } catch (e) {
      toast(e.message || "Rematch failed");
    }
  };

  refresh();
  pollTimer = setInterval(refresh, 1500);
})();
