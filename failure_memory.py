import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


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
            data = []
            for r in rows:
                item = dict(r)
                item["tags"] = json.loads(item["tags"])
                item["proof_bundle"] = json.loads(item["proof_bundle"]) if item["proof_bundle"] else None
                data.append(item)

        Path(output_path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        return len(data)
