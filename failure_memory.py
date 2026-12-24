import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


def read_lessons_file(path) -> List[Dict]:
    """Read a lessons JSON file. An unreadable file is an error, never an empty list."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{path} is not valid JSON, so it was left untouched: {e}") from e
    if isinstance(data, dict):
        data = data.get("lessons")
    if not isinstance(data, list):
        raise ValueError(f"{path} does not contain a list of lessons, so it was left untouched.")
    return data


def write_lessons_file(path, lessons: List[Dict]) -> None:
    """Replace the file in one step, so a crash cannot leave it half written."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(lessons, indent=2), encoding="utf-8")
    os.replace(tmp, path)


class FailureMemory:
    def __init__(self, db_path: str = "evolve_memory.db"):
        self.db_path = Path(db_path)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS lessons (
                    id TEXT PRIMARY KEY,
                    error_signature TEXT NOT NULL,
                    root_cause TEXT NOT NULL,
                    general_rule TEXT NOT NULL,
                    pattern_hint TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'active',
                    critic_source TEXT NOT NULL DEFAULT 'local',
                    task_id TEXT,
                    verified_by_test_hash TEXT,
                    proof_bundle TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            for col in ("times_injected", "times_helped", "times_failed"):
                try:
                    conn.execute(f"ALTER TABLE lessons ADD COLUMN {col} INTEGER DEFAULT 0")
                except sqlite3.OperationalError:
                    pass
            conn.commit()

    @staticmethod
    def _make_id(error_signature: str, general_rule: str) -> str:
        payload = f"{error_signature.strip()}|{general_rule.strip()}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:16]

    def add_lesson(
        self,
        error_signature: str,
        root_cause: str,
        general_rule: str,
        pattern_hint: str,
        tags: List[str],
        task_id: str,
        test_code: str,
        passing_code: Optional[str] = None,
        critic_source: str = "local",
        status: str = "active",
    ) -> str:
        lesson_id = self._make_id(error_signature, general_rule)
        test_hash = hashlib.sha256(test_code.encode("utf-8")).hexdigest()[:16]
        proof_bundle = json.dumps(
            {
                "test_code": test_code,
                "passing_code": passing_code,
                "pytest_exit_code": 0 if passing_code else None,
            }
        )
        now = datetime.now(timezone.utc).isoformat()
        clean_tags = sorted(set(t.lower().strip() for t in tags if t.strip()))

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO lessons (
                    id, error_signature, root_cause, general_rule, pattern_hint,
                    tags, status, critic_source, task_id, verified_by_test_hash,
                    proof_bundle, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lesson_id,
                    error_signature,
                    root_cause,
                    general_rule,
                    pattern_hint,
                    json.dumps(clean_tags),
                    status,
                    critic_source,
                    task_id,
                    test_hash,
                    proof_bundle,
                    now,
                ),
            )
            conn.commit()
        return lesson_id

    def get_relevant_rules(self, task_tags: List[str], limit: int = 5) -> List[Dict]:
        target = set(t.lower().strip() for t in task_tags)
        if not target:
            return []

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, error_signature, root_cause, general_rule, pattern_hint, tags, critic_source "
                "FROM lessons WHERE status = 'active' ORDER BY created_at DESC"
            ).fetchall()

        matched = []
        for r in rows:
            lesson_tags = set(json.loads(r["tags"]))
            if target & lesson_tags:
                matched.append(dict(r))
            if len(matched) >= limit:
                break
        return matched

    def export_json(self, output_path: str = "lessons_export.json") -> int:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM lessons WHERE status = 'active' ORDER BY created_at ASC").fetchall()
            known_ids = {r[0] for r in conn.execute("SELECT id FROM lessons")}
            data = []
            for r in rows:
                item = dict(r)
                item["tags"] = json.loads(item["tags"])
                item["proof_bundle"] = json.loads(item["proof_bundle"]) if item["proof_bundle"] else None
                data.append(item)

        # Keep lessons that live only in the file, such as those saved through the MCP server.
        kept = [x for x in read_lessons_file(output_path) if x.get("id") not in known_ids]
        write_lessons_file(output_path, data + kept)
        return len(data)

    def record_outcome(self, lesson_ids: list[str], helped: bool, demote_after: int = 5):
        if not lesson_ids:
            return
        with sqlite3.connect(self.db_path) as conn:
            for lid in lesson_ids:
                if helped:
                    conn.execute(
                        "UPDATE lessons SET times_injected = times_injected + 1, times_helped = times_helped + 1 WHERE id = ?",
                        (lid,),
                    )
                else:
                    conn.execute(
                        "UPDATE lessons SET times_injected = times_injected + 1, times_failed = times_failed + 1 WHERE id = ?",
                        (lid,),
                    )
                    conn.execute(
                        "UPDATE lessons SET status = 'quarantined' WHERE id = ? AND times_failed >= ? AND times_helped = 0",
                        (lid, demote_after),
                    )
            conn.commit()

    def get_telemetry_summary(self) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, task_id, status, times_injected, times_helped, times_failed FROM lessons ORDER BY times_helped DESC, times_injected DESC"
            ).fetchall()
            return [dict(r) for r in rows]

