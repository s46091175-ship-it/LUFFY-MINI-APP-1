"""
Lightweight HTTPS-ready server for LUFFY Tic Tac Toe Mini App.
Serves ./miniapp static files + /api/ttt/* JSON.

Run (same machine as bot, or separately):
  pip install aiohttp
  python miniapp_server.py

Then set in bot:
  MINIAPP_URL = "https://YOUR-PUBLIC-HTTPS-URL"
"""

import os
import sqlite3
import json
from aiohttp import web

DB_FILE = os.environ.get("DB_FILE", "/tmp/luffy_ttt.db")
PORT = int(os.environ.get("PORT") or os.environ.get("MINIAPP_PORT", "8088"))
STATIC_DIR = os.path.join(os.path.dirname(__file__), "miniapp")

WINS = [
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
]


def db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    conn = db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ttt_rooms (
            room_id TEXT PRIMARY KEY,
            p1 INTEGER, p1_name TEXT,
            p2 INTEGER, p2_name TEXT,
            board TEXT,
            turn INTEGER,
            status TEXT,
            winner INTEGER,
            winner_name TEXT,
            win_line TEXT,
            updated REAL
        )"""
    )
    conn.commit()
    conn.close()


def get_room(room_id: str):
    conn = db()
    row = conn.execute("SELECT * FROM ttt_rooms WHERE room_id=?", (room_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["board"] = json.loads(d["board"] or '["","","","","","","","",""]')
    d["win_line"] = json.loads(d["win_line"] or "[]")
    return d


def save_room(r: dict):
    conn = db()
    conn.execute(
        """INSERT OR REPLACE INTO ttt_rooms
        (room_id,p1,p1_name,p2,p2_name,board,turn,status,winner,winner_name,win_line,updated)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            r["room_id"], r["p1"], r["p1_name"], r["p2"], r["p2_name"],
            json.dumps(r["board"]), r["turn"], r["status"],
            r.get("winner"), r.get("winner_name"),
            json.dumps(r.get("win_line") or []), r.get("updated", 0),
        ),
    )
    conn.commit()
    conn.close()


def check_win(board):
    for a, b, c in WINS:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a], [a, b, c]
    if all(board):
        return "draw", []
    return None, []


async def handle_state(request: web.Request):
    room = request.rel_url.query.get("room", "")
    r = get_room(room)
    if not r:
        return web.json_response({"error": "Room not found"}, status=404)
    return web.json_response(r)


async def handle_move(request: web.Request):
    data = await request.json()
    room = data.get("room")
    uid = int(data.get("user_id") or 0)
    cell = int(data.get("cell"))
    r = get_room(room)
    if not r:
        return web.json_response({"error": "Room not found"}, status=404)
    if r["status"] != "playing":
        return web.json_response({"error": "Game finished"}, status=400)
    if uid not in (r["p1"], r["p2"]):
        return web.json_response({"error": "Not a player"}, status=403)
    if r["turn"] != uid:
        return web.json_response({"error": "Not your turn"}, status=400)
    if cell < 0 or cell > 8 or r["board"][cell]:
        return web.json_response({"error": "Invalid cell"}, status=400)

    sym = "X" if uid == r["p1"] else "O"
    r["board"][cell] = sym
    winner_sym, line = check_win(r["board"])
    if winner_sym == "draw":
        r["status"] = "finished"
        r["winner"] = 0
        r["winner_name"] = "Draw"
        r["win_line"] = []
    elif winner_sym:
        r["status"] = "finished"
        r["winner"] = r["p1"] if winner_sym == "X" else r["p2"]
        r["winner_name"] = r["p1_name"] if winner_sym == "X" else r["p2_name"]
        r["win_line"] = line
    else:
        r["turn"] = r["p2"] if uid == r["p1"] else r["p1"]
    import time
    r["updated"] = time.time()
    save_room(r)
    return web.json_response(r)


async def handle_rematch(request: web.Request):
    data = await request.json()
    room = data.get("room")
    r = get_room(room)
    if not r:
        return web.json_response({"error": "Room not found"}, status=404)
    r["board"] = [""] * 9
    r["status"] = "playing"
    r["turn"] = r["p1"]
    r["winner"] = None
    r["winner_name"] = None
    r["win_line"] = []
    import time
    r["updated"] = time.time()
    save_room(r)
    return web.json_response(r)


async def handle_create(request: web.Request):
    """Called by the bot to create a room."""
    data = await request.json()
    import time
    r = {
        "room_id": data["room_id"],
        "p1": int(data["p1"]),
        "p1_name": data.get("p1_name") or "Player 1",
        "p2": int(data["p2"]),
        "p2_name": data.get("p2_name") or "Player 2",
        "board": [""] * 9,
        "turn": int(data["p1"]),
        "status": "playing",
        "winner": None,
        "winner_name": None,
        "win_line": [],
        "updated": time.time(),
    }
    save_room(r)
    return web.json_response(r)


@web.middleware
async def cors_middleware(request, handler):
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


def main():
    init()
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_get("/api/ttt/state", handle_state)
    app.router.add_post("/api/ttt/move", handle_move)
    app.router.add_post("/api/ttt/rematch", handle_rematch)
    app.router.add_post("/api/ttt/create", handle_create)
    app.router.add_static("/", STATIC_DIR, show_index=True)
    print(f"Mini App server on http://0.0.0.0:{PORT}")
    print(f"Static: {STATIC_DIR}")
    web.run_app(app, host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    main()
