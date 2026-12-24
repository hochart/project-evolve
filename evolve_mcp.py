from pathlib import Path
import json
import sqlite3
from datetime import datetime, timezone
from mcp.server import MCPServer

mcp = MCPServer("Evolve AI")

BASE_DIR = Path(__file__).resolve().parent
LESSONS_EXPORT = BASE_DIR / "lessons_export.json"
PEER_DB = BASE_DIR / "peer_memory.db"


def _load_lessons() -> list[dict]:
    """Load verified lessons from lessons_export.json or peer_memory.db."""
    lessons: list[dict] = []
    if LESSONS_EXPORT.exists():
        try:
            data = json.loads(LESSONS_EXPORT.read_text(encoding="utf-8"))
            if isinstance(data, list):
                lessons.extend(data)
            elif isinstance(data, dict):
                lessons.extend(data.get("lessons", []))
        except Exception:
            pass
    if PEER_DB.exists():
        try:
            with sqlite3.connect(str(PEER_DB)) as conn:
                conn.row_factory = sqlite3.Row
                tables = {
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "lessons" in tables:
                    for row in conn.execute("SELECT * FROM lessons LIMIT 200"):
                        lessons.append(dict(row))
        except Exception:
            pass
    return lessons


@mcp.tool()
def recall_verified_lessons(query: str, limit: int = 5) -> dict:
    """Search Evolve AI's local verified lessons relevant to a task or error."""
    terms = [t for t in query.lower().split() if len(t) > 2]
    scored = []
    for item in _load_lessons():
        blob = json.dumps(item).lower()
        score = sum(1 for t in terms if t in blob)
        if score > 0 or not terms:
            scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {
        "query": query,
        "count": len(scored[:limit]),
        "lessons": [x[1] for x in scored[:limit]],
    }


@mcp.tool()
def record_verified_lesson(
    task: str,
    failure_summary: str,
    verified_lesson: str,
    verification_proof: str,
) -> dict:
    """Record a new verified failure-to-lesson entry into lessons_export.json."""
    existing = []
    if LESSONS_EXPORT.exists():
        try:
            raw = json.loads(LESSONS_EXPORT.read_text(encoding="utf-8"))
            existing = raw if isinstance(raw, list) else raw.get("lessons", [])
        except Exception:
            existing = []

    entry = {
        "id": f"lesson-{int(datetime.now(timezone.utc).timestamp())}",
        "task": task,
        "failure": failure_summary,
        "lesson": verified_lesson,
        "proof": verification_proof,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    existing.append(entry)
    LESSONS_EXPORT.write_text(
        json.dumps(existing, indent=2), encoding="utf-8"
    )
    return {"status": "saved", "entry": entry}


@mcp.resource("evolve://lessons/latest")
def latest_lessons() -> str:
    """Return the latest verified lessons as JSON context."""
    return json.dumps(_load_lessons()[-20:], indent=2)


if __name__ == "__main__":
    mcp.run()
