from pathlib import Path
import sqlite3, datetime, uuid, json

DB_PATH = Path(__file__).parent / "chats.db"

def _conn():
    c = sqlite3.connect(str(DB_PATH))
    c.execute("""
        CREATE TABLE IF NOT EXISTS chats (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            mode TEXT DEFAULT 'chat',
            updated_at TEXT NOT NULL,
            messages TEXT DEFAULT '[]',
            pinned INTEGER DEFAULT 0,
            archived INTEGER DEFAULT 0
        )
    """)
    cols = {r[1] for r in c.execute("PRAGMA table_info(chats)").fetchall()}
    if "pinned" not in cols:
        c.execute("ALTER TABLE chats ADD COLUMN pinned INTEGER DEFAULT 0")
    if "archived" not in cols:
        c.execute("ALTER TABLE chats ADD COLUMN archived INTEGER DEFAULT 0")
    return c

def list_chats(q: str = "", limit: int = 50, include_archived: bool = False):
    with _conn() as c:
        arch_sql = "" if include_archived else "AND COALESCE(archived, 0) = 0"
        if q.strip():
            like = f"%{q.strip().lower()}%"
            rows = c.execute(
                f"SELECT id, title, mode, updated_at, COALESCE(pinned,0), COALESCE(archived,0) "
                f"FROM chats WHERE LOWER(title) LIKE ? {arch_sql} "
                f"ORDER BY COALESCE(pinned,0) DESC, updated_at DESC LIMIT ?",
                (like, limit)
            ).fetchall()
        else:
            rows = c.execute(
                f"SELECT id, title, mode, updated_at, COALESCE(pinned,0), COALESCE(archived,0) "
                f"FROM chats WHERE 1=1 {arch_sql} "
                f"ORDER BY COALESCE(pinned,0) DESC, updated_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
    return [
        {"id": r[0], "title": r[1], "mode": r[2], "updated_at": r[3], "pinned": bool(r[4]), "archived": bool(r[5])}
        for r in rows
    ]

def get_chat(chat_id: str):
    with _conn() as c:
        r = c.execute(
            "SELECT id, title, mode, updated_at, messages, COALESCE(pinned,0), COALESCE(archived,0) FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()
    if not r:
        return None
    return {
        "id": r[0], "title": r[1], "mode": r[2], "updated_at": r[3],
        "messages": json.loads(r[4] or "[]"), "pinned": bool(r[5]), "archived": bool(r[6])
    }

def upsert_chat(chat_id: str, title: str, mode: str = "chat", message: str = ""):
    cid = (chat_id or "").strip() or str(uuid.uuid4())[:12]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existing = get_chat(cid)
    msgs = existing["messages"] if existing else []
    if message.strip():
        msgs.append({"role": "user", "text": message.strip(), "ts": now})
    final_title = (title or (existing["title"] if existing else "") or message[:42] or "New chat").strip()
    if len(final_title) > 48:
        final_title = final_title[:45] + "..."
    with _conn() as c:
        c.execute(
            "INSERT INTO chats (id, title, mode, updated_at, messages, pinned, archived) VALUES (?, ?, ?, ?, ?, 0, 0) "
            "ON CONFLICT(id) DO UPDATE SET title=excluded.title, mode=excluded.mode, updated_at=excluded.updated_at, messages=excluded.messages",
            (cid, final_title, mode or "chat", now, json.dumps(msgs))
        )
    return {"id": cid, "title": final_title, "mode": mode or "chat", "updated_at": now}

def rename_chat(chat_id: str, title: str):
    clean = (title or "").strip()
    if not clean:
        return False
    with _conn() as c:
        cur = c.execute("UPDATE chats SET title = ? WHERE id = ?", (clean[:60], chat_id))
        return cur.rowcount > 0

def toggle_pin(chat_id: str):
    with _conn() as c:
        r = c.execute("SELECT COALESCE(pinned,0) FROM chats WHERE id = ?", (chat_id,)).fetchone()
        if not r:
            return False
        new_val = 0 if r[0] else 1
        c.execute("UPDATE chats SET pinned = ? WHERE id = ?", (new_val, chat_id))
        return bool(new_val)

def archive_chat(chat_id: str):
    with _conn() as c:
        cur = c.execute("UPDATE chats SET archived = 1, pinned = 0 WHERE id = ?", (chat_id,))
        return cur.rowcount > 0

def duplicate_chat(chat_id: str):
    orig = get_chat(chat_id)
    if not orig:
        return None
    new_id = str(uuid.uuid4())[:12]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_title = (orig["title"] + " (copy)")[:60]
    with _conn() as c:
        c.execute(
            "INSERT INTO chats (id, title, mode, updated_at, messages, pinned, archived) VALUES (?, ?, ?, ?, ?, 0, 0)",
            (new_id, new_title, orig["mode"], now, json.dumps(orig["messages"]))
        )
    return {"id": new_id, "title": new_title, "mode": orig["mode"], "updated_at": now}

def delete_chat(chat_id: str):
    with _conn() as c:
        cur = c.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        return cur.rowcount > 0

def append_message(chat_id: str, role: str, text: str):
    cid = (chat_id or "").strip()
    clean = (text or "").strip()
    if not cid or not clean:
        return None
    existing = get_chat(cid)
    if not existing:
        return None
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    msgs = existing["messages"]
    if msgs and msgs[-1].get("role") == role and msgs[-1].get("text") == clean:
        return existing
    msgs.append({"role": role, "text": clean, "ts": now})
    with _conn() as c:
        c.execute(
            "UPDATE chats SET messages = ?, updated_at = ? WHERE id = ?",
            (json.dumps(msgs), now, cid)
        )
    return {"id": cid, "messages": msgs, "updated_at": now}
