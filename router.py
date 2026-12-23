import random
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "routing_log.db"

ARMS = {
    "edge_2b":       {"model": "qwen3.5:2b",        "strategy": "direct",      "temp": 0.1},
    "fast_7b":       {"model": "qwen2.5-coder:7b",  "strategy": "direct",      "temp": 0.1},
    "memory_7b":     {"model": "qwen2.5-coder:7b",  "strategy": "failure_mem", "temp": 0.2},
    "decomposed_7b": {"model": "qwen2.5-coder:7b",  "strategy": "decompose",   "temp": 0.2},
    "balanced_9b":   {"model": "qwen3.5:9b",        "strategy": "direct",      "temp": 0.1},
    "critic_14b":    {"model": "qwen2.5-coder:14b", "strategy": "meta_critic", "temp": 0.1},
    "heavy_27b":     {"model": "qwen3.5:27b",       "strategy": "meta_critic", "temp": 0.1},
}

def init_db(db_path: Path = DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS routing_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT,
                task_bucket TEXT,
                arm_id TEXT,
                attempt_num INTEGER,
                passed INTEGER,
                latency_sec REAL,
                tokens_used INTEGER,
                error_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

def classify_task(prompt: str) -> str:
    text = prompt.lower()
    hard_signals = ("async", "thread", "sql", "regex", "recursion", "refactor", "architecture", "api")
    if len(prompt) > 600 or any(k in text for k in hard_signals):
        return "hard"
    if len(prompt) > 200:
        return "medium"
    return "easy"

def select_arm(task_bucket: str, epsilon: float = 0.15, db_path: Path = DB_PATH) -> str:
    init_db(db_path)
    if random.random() < epsilon:
        return random.choice(list(ARMS.keys()))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("""
            SELECT arm_id, AVG(passed - 0.05 * latency_sec) AS reward
            FROM routing_log
            WHERE task_bucket = ?
            GROUP BY arm_id
            ORDER BY reward DESC
        """, (task_bucket,)).fetchall()

    if rows:
        return rows[0][0]

    return {"easy": "fast_7b", "medium": "balanced_9b", "hard": "critic_14b"}.get(task_bucket, "fast_7b")

def log_outcome(
    task_id: str,
    task_bucket: str,
    arm_id: str,
    attempt_num: int,
    passed: bool,
    latency_sec: float,
    tokens_used: int = 0,
    error_type: str = "",
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            INSERT INTO routing_log
            (task_id, task_bucket, arm_id, attempt_num, passed, latency_sec, tokens_used, error_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_id, task_bucket, arm_id, attempt_num, int(passed), latency_sec, tokens_used, error_type))
        conn.commit()

if __name__ == "__main__":
    init_db()
    print(f"Initialized {DB_PATH} with {len(ARMS)} routing arms: {list(ARMS.keys())}")
