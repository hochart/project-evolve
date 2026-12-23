import argparse
import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

DB_PATH = Path(__file__).parent / "memory_trust.db"

def init_db(db_path: Path = DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lesson_trust (
                lesson_id TEXT PRIMARY KEY,
                source TEXT DEFAULT 'local',        -- local | peer:<node_id>
                tags TEXT DEFAULT '[]',             -- JSON list of tags
                general_rule TEXT NOT NULL,
                times_applied INTEGER DEFAULT 0,
                times_helped INTEGER DEFAULT 0,
                trust_score REAL DEFAULT 0.5,       -- 0.0 to 1.0
                status TEXT DEFAULT 'probationary', -- probationary | trusted | demoted
                regression_passed INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

def register_lesson(
    lesson_id: str,
    general_rule: str,
    tags: Optional[List[str]] = None,
    source: str = "local",
    db_path: Path = DB_PATH,
) -> Dict:
    init_db(db_path)
    # Peer lessons always start probationary (0.5); local starts at 0.5 until verified
    initial_trust = 0.5
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            INSERT INTO lesson_trust (lesson_id, source, tags, general_rule, trust_score, status)
            VALUES (?, ?, ?, ?, ?, 'probationary')
            ON CONFLICT(lesson_id) DO NOTHING
        """, (lesson_id, source, json.dumps(tags or []), general_rule, initial_trust))
        conn.commit()
    return get_lesson(lesson_id, db_path)

def get_lesson(lesson_id: str, db_path: Path = DB_PATH) -> Optional[Dict]:
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM lesson_trust WHERE lesson_id = ?", (lesson_id,)).fetchone()
        return dict(row) if row else None

def record_outcome(lesson_id: str, helped: bool, db_path: Path = DB_PATH) -> Dict:
    """Update win rate and auto-promote or demote based on real pytest outcomes."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM lesson_trust WHERE lesson_id = ?", (lesson_id,)).fetchone()
        if not row:
            raise ValueError(f"Unknown lesson_id: {lesson_id}")

        applied = row["times_applied"] + 1
        wins = row["times_helped"] + (1 if helped else 0)
        # Smoothed Laplace trust score so 1 lucky run doesn't jump to 1.0
        trust = round((wins + 1.0) / (applied + 2.0), 3)

        status = row["status"]
        if applied >= 2 and trust >= 0.65 and row["regression_passed"] == 1:
            status = "trusted"
        elif applied >= 3 and trust < 0.35:
            status = "demoted"

        conn.execute("""
            UPDATE lesson_trust
            SET times_applied = ?, times_helped = ?, trust_score = ?, status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE lesson_id = ?
        """, (applied, wins, trust, status, lesson_id))
        conn.commit()
    return get_lesson(lesson_id, db_path)

def run_regression_gate(lesson_id: str, test_cmd: str = "pytest -q", cwd: Optional[Path] = None, db_path: Path = DB_PATH) -> Dict:
    """Verify the lesson does not break pinned regression tests before approving for sync."""
    init_db(db_path)
    run_cwd = cwd or Path(__file__).parent
    proc = subprocess.run(
        test_cmd,
        cwd=run_cwd,
        shell=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    # pytest exit code 0 = all passed, 5 = no tests collected (treat as unverified)
    passed = 1 if proc.returncode == 0 else 0
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            UPDATE lesson_trust
            SET regression_passed = ?,
                status = CASE
                    WHEN ? = 1 AND trust_score >= 0.65 THEN 'trusted'
                    WHEN ? = 0 THEN 'demoted'
                    ELSE status
                END,
                updated_at = CURRENT_TIMESTAMP
            WHERE lesson_id = ?
        """, (passed, passed, passed, lesson_id))
        conn.commit()
    return {
        "lesson_id": lesson_id,
        "regression_passed": bool(passed),
        "returncode": proc.returncode,
        "output": (proc.stdout + "\n" + proc.stderr).strip()[:500],
        "lesson": get_lesson(lesson_id, db_path),
    }

def retrieve_top_lessons(tags: List[str], limit: int = 5, db_path: Path = DB_PATH) -> List[Dict]:
    """Retrieve only the top trusted/probationary lessons matching the task tags."""
    init_db(db_path)
    tag_set = {t.lower() for t in tags}
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT * FROM lesson_trust
            WHERE status != 'demoted'
            ORDER BY (status = 'trusted') DESC, trust_score DESC
        """).fetchall()

    scored = []
    for r in rows:
        item = dict(r)
        item_tags = {t.lower() for t in json.loads(item["tags"] or "[]")}
        overlap = len(tag_set & item_tags) if tag_set else 1
        if overlap > 0 or not tag_set:
            scored.append((overlap, item["trust_score"], item))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2] for x in scored[:limit]]

def export_trusted_lessons(out_path: Path = Path("trusted_lessons_export.json"), db_path: Path = DB_PATH) -> int:
    """Export ONLY trusted, regression-verified lessons for safe sync.py distribution."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT lesson_id, source, tags, general_rule, trust_score, times_applied, times_helped
            FROM lesson_trust
            WHERE status = 'trusted' AND regression_passed = 1
            ORDER BY trust_score DESC
        """).fetchall()
    data = [dict(r) for r in rows]
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return len(data)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evolution AI — Division 3 Lesson Scoring & Regression Gate")
    parser.add_argument("--export", help="Export trusted, regression-verified lessons to JSON path")
    parser.add_argument("--list", action="store_true", help="List all lessons and their trust scores")
    args = parser.parse_args()

    init_db()
    if args.export:
        n = export_trusted_lessons(Path(args.export))
        print(f"Exported {n} trusted lessons to {args.export}")
    elif args.list:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            for r in conn.execute("SELECT lesson_id, status, trust_score, times_helped, times_applied, regression_passed FROM lesson_trust ORDER BY trust_score DESC"):
                print(dict(r))
    else:
        print(f"Initialized {DB_PATH}")
