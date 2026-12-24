from pathlib import Path
import sqlite3, datetime, re

DB_PATH = Path(__file__).parent / "recall_memory.db"

def _conn():
    c = sqlite3.connect(str(DB_PATH))
    c.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            text TEXT NOT NULL
        )
    """)
    return c

def save_entry(text: str, role: str = "user"):
    clean = (text or "").strip()
    if len(clean) < 3:
        return None
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        cur = c.execute("INSERT INTO entries (ts, role, text) VALUES (?, ?, ?)", (ts, role, clean))
        return {"id": cur.lastrowid, "ts": ts, "role": role, "text": clean}

def search_entries(query: str, limit: int = 8):
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", (query or "").lower()) if len(w) > 1]
    with _conn() as c:
        if not words:
            rows = c.execute(
                "SELECT id, ts, role, text FROM entries ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
        else:
            clauses = " AND ".join(["LOWER(text) LIKE ?" for _ in words])
            params = [f"%{w}%" for w in words] + [limit]
            rows = c.execute(
                f"SELECT id, ts, role, text FROM entries WHERE {clauses} ORDER BY id DESC LIMIT ?",
                params
            ).fetchall()
    return [{"id": r[0], "ts": r[1], "role": r[2], "text": r[3]} for r in rows]
