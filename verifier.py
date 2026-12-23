import argparse
import ast
import hashlib
import json
import re
import sqlite3
import subprocess
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional

MEMORY_DB = Path(__file__).parent / "memory_trust.db"

def normalize_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

def ast_fingerprint(code: str) -> str:
    """Hash structural Python AST (ignoring variable names/comments where possible)."""
    try:
        tree = ast.parse(code)
        dumped = ast.dump(tree, include_attributes=False)
    except SyntaxError:
        dumped = normalize_text(code)
    return hashlib.sha256(dumped.encode("utf-8")).hexdigest()[:16]

def check_rule_novelty(rule_text: str, db_path: Path = MEMORY_DB, threshold: float = 0.80) -> Dict:
    """Compare a candidate lesson rule against existing rules in memory_trust.db."""
    norm_new = normalize_text(rule_text)
    if not db_path.exists():
        return {"is_novel": True, "max_similarity": 0.0, "matched_lesson": None}

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT lesson_id, general_rule FROM lesson_trust").fetchall()

    best_sim = 0.0
    best_id: Optional[str] = None
    for lesson_id, existing_rule in rows:
        sim = SequenceMatcher(None, norm_new, normalize_text(existing_rule)).ratio()
        if sim > best_sim:
            best_sim = sim
            best_id = lesson_id

    return {
        "is_novel": best_sim < threshold,
        "max_similarity": round(best_sim, 3),
        "matched_lesson": best_id if best_sim >= threshold else None,
    }

def run_hidden_tests(repo_dir: Path, hidden_test_cmd: str) -> Dict:
    """Run unseen/out-of-distribution tests against the candidate repo."""
    proc = subprocess.run(
        hidden_test_cmd,
        cwd=repo_dir,
        shell=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return {
        "passed": proc.returncode == 0,
        "returncode": proc.returncode,
        "output": (proc.stdout + "\n" + proc.stderr).strip()[:500],
    }

def verify_report(
    report_path: Path,
    repo_dir: Path,
    hidden_test_cmd: Optional[str] = None,
    candidate_rule: Optional[str] = None,
    out_path: Optional[Path] = None,
) -> Dict:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    visible_pass = report.get("status") == "VERIFIED_PASS"

    # 1. Diff fingerprint for auditability
    diff_text = report.get("diff", "")
    diff_hash = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()[:16]

    # 2. Hidden / OOD test check
    ood_result = None
    if hidden_test_cmd:
        ood_result = run_hidden_tests(repo_dir, hidden_test_cmd)

    # 3. Novelty check
    novelty_result = None
    if candidate_rule:
        novelty_result = check_rule_novelty(candidate_rule)

    # 4. Final scientific badge
    ood_ok = True if ood_result is None else ood_result["passed"]
    if visible_pass and ood_ok:
        badge = "SCIENTIFICALLY_VERIFIED" if ood_result is not None else "VERIFIED_PASS_ONLY"
    else:
        badge = "FAILED_VERIFICATION"

    manifest = {
        "badge": badge,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "visible_pass": visible_pass,
        "diff_sha256": diff_hash,
        "ood_check": ood_result,
        "novelty_check": novelty_result,
    }
    report["scientific_verification"] = manifest

    target = out_path or report_path
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return manifest

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evolution AI — Division 4 Scientific Integrity Verifier")
    parser.add_argument("--report", default="verification_report.json", help="Input verification report from repo_runner.py")
    parser.add_argument("--repo", required=True, help="Path to patched repository")
    parser.add_argument("--hidden-test-cmd", default=None, help="Unseen/OOD pytest command")
    parser.add_argument("--rule", default=None, help="Candidate lesson rule to check for novelty")
    args = parser.parse_args()

    res = verify_report(
        Path(args.report),
        Path(args.repo),
        hidden_test_cmd=args.hidden_test_cmd,
        candidate_rule=args.rule,
    )
    print(json.dumps(res, indent=2))
