import argparse
import difflib
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from router import ARMS, classify_task, select_arm, log_outcome

IGNORE_PATTERNS = shutil.ignore_patterns(".git", ".venv", "__pycache__", ".pytest_cache", "node_modules")

def call_ollama_json(model: str, prompt: str, temp: float = 0.1) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "system": (
            "You are an autonomous software engineer. "
            "Respond ONLY with valid JSON mapping relative file paths to their complete updated file contents. "
            "Example: {\"src/app.py\": \"def add(a, b):\\n    return a + b\\n\"}"
        ),
        "stream": False,
        "format": "json",
        "options": {"temperature": temp},
    }
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("response", "").strip()

def snapshot_repo_text(repo_dir: Path, max_chars: int = 12000) -> str:
    chunks = []
    total = 0
    for p in sorted(repo_dir.rglob("*.py")):
        rel = p.relative_to(repo_dir).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        block = f"### FILE: {rel}\n{text}\n"
        if total + len(block) > max_chars:
            break
        chunks.append(block)
        total += len(block)
    return "\n".join(chunks)

def compute_diff(orig_dir: Path, work_dir: Path, changed_files: list[str]) -> str:
    diffs = []
    for rel in changed_files:
        orig_file = orig_dir / rel
        new_file = work_dir / rel
        old_lines = orig_file.read_text(encoding="utf-8", errors="replace").splitlines(True) if orig_file.exists() else []
        new_lines = new_file.read_text(encoding="utf-8", errors="replace").splitlines(True) if new_file.exists() else []
        diffs.extend(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{rel}", tofile=f"b/{rel}"))
    return "".join(diffs)

def run_pytest(cwd: Path, test_cmd: str) -> tuple[bool, str]:
    proc = subprocess.run(
        test_cmd,
        cwd=cwd,
        shell=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output

def run_repo_task(repo_path: Path, task: str, test_cmd: str = "pytest -q", max_retries: int = 3, apply_on_pass: bool = False) -> dict:
    repo_path = repo_path.resolve()
    bucket = classify_task(task)
    report = {
        "repo": str(repo_path),
        "task": task,
        "bucket": bucket,
        "status": "FAILED",
        "attempts": [],
        "changed_files": [],
        "diff": "",
    }

    with tempfile.TemporaryDirectory(prefix="evolve_repo_") as tmp:
        work_dir = Path(tmp) / repo_path.name
        shutil.copytree(repo_path, work_dir, ignore=IGNORE_PATTERNS)

        last_error = ""
        for attempt in range(1, max_retries + 1):
            arm_id = select_arm(bucket, epsilon=0.15)
            arm = ARMS[arm_id]
            repo_context = snapshot_repo_text(work_dir)
            retry_note = f"\n\nPREVIOUS TEST FAILURE:\n{last_error[:2000]}\nFix the root cause." if last_error else ""
            prompt = f"TASK:\n{task}\n\nREPOSITORY FILES:\n{repo_context}{retry_note}"

            t0 = time.perf_counter()
            raw = call_ollama_json(arm["model"], prompt, temp=arm["temp"])
            try:
                patch_map = json.loads(raw)
                if not isinstance(patch_map, dict):
                    raise ValueError("Model output was not a JSON object.")
            except Exception as e:
                ok, output = False, f"JSONParseError: {e}"
                changed = []
            else:
                changed = []
                for rel, content in patch_map.items():
                    target = (work_dir / rel).resolve()
                    if not str(target).startswith(str(work_dir.resolve())):
                        continue  # prevent path traversal
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(str(content), encoding="utf-8")
                    changed.append(rel)
                ok, output = run_pytest(work_dir, test_cmd)

            latency = round(time.perf_counter() - t0, 2)
            err_type = "" if ok else (output.splitlines()[-1][:80] if output else "FAIL")
            log_outcome(
                task_id=f"repo:{repo_path.name}",
                task_bucket=bucket,
                arm_id=arm_id,
                attempt_num=attempt,
                passed=ok,
                latency_sec=latency,
                tokens_used=len(raw) // 4,
                error_type=err_type,
            )

            report["attempts"].append({
                "attempt": attempt,
                "arm_id": arm_id,
                "model": arm["model"],
                "passed": ok,
                "latency_sec": latency,
                "error_summary": err_type,
            })

            print(f"  [Attempt {attempt}/{max_retries}] arm={arm_id} ({arm['model']}) | passed={ok} | {latency}s")
            if ok:
                report["status"] = "VERIFIED_PASS"
                report["changed_files"] = changed
                report["diff"] = compute_diff(repo_path, work_dir, changed)
                report["pytest_output"] = output
                if apply_on_pass:
                    for rel in changed:
                        dest = repo_path / rel
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(work_dir / rel, dest)
                break
            last_error = output

    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evolution AI — Division 2 Autonomous Repo Runner")
    parser.add_argument("--repo", required=True, help="Path to target Python repository")
    parser.add_argument("--task", required=True, help="Engineering goal or bug fix instruction")
    parser.add_argument("--test-cmd", default="pytest -q", help="Verification command")
    parser.add_argument("--max-retries", type=int, default=3, help="Max autonomous attempts")
    parser.add_argument("--apply", action="store_true", help="Apply verified patch back to target repo")
    parser.add_argument("--report", default="verification_report.json", help="Output verification certificate JSON")
    args = parser.parse_args()

    res = run_repo_task(Path(args.repo), args.task, args.test_cmd, args.max_retries, args.apply)
    out_path = Path(args.report)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"\nResult: {res['status']} | Changed: {res['changed_files']} | Certificate saved to {out_path}")
    if res["diff"]:
        print("\n--- VERIFIED DIFF ---")
        print(res["diff"])
