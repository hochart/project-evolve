import time
from router import ARMS, classify_task, select_arm, log_outcome
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

from failure_memory import FailureMemory
from tasks import HOLDOUT_TASKS, TRAIN_TASKS

OLLAMA_URL = "http://localhost:11434/api/generate"


def call_ollama(model: str, prompt: str, system: str = "") -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {"temperature": 0.1},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("response", "").strip()


def call_frontier_critic(prompt: str) -> Tuple[str, str]:
    """Uses ANTHROPIC_API_KEY or GEMINI_API_KEY if set in env. Returns (text, source)."""
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_key:
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": os.environ.get("ANTHROPIC_CRITIC_MODEL", "claude-sonnet-4-20250514"),
            "max_tokens": 500,
            "system": "Output valid JSON only. No markdown fences.",
            "messages": [{"role": "user", "content": prompt}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": anthropic_key,
                "anthropic-version": "2023-06-01",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["content"][0]["text"].strip(), "anthropic"

    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        model_name = os.environ.get("GEMINI_CRITIC_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip(), "gemini"

    return "", "none"


def extract_python_code(text: str) -> str:
    match = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def run_pytest_sandbox(solution_code: str, test_code: str) -> Tuple[bool, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        (tmp / "solution.py").write_text("from __future__ import annotations\n" + solution_code, encoding="utf-8")
        (tmp / "test_solution.py").write_text(test_code, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "test_solution.py"],
            cwd=tmp,
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = (result.stdout + "\n" + result.stderr).strip()
        return result.returncode == 0, output


def extract_lesson(
    model: str,
    task_prompt: str,
    failed_code: str,
    failed_traceback: str,
    exhausted_retries: bool,
) -> Tuple[Dict[str, str], str]:
    critic_prompt = f"""You are a senior Python code critic. Analyze this failure and output ONLY a JSON object with keys:
"error_signature": short label of the failure type (max 8 words)
"root_cause": exact bug in the code (1 sentence)
"general_rule": a specific, reusable engineering rule—NOT generic advice like 'validate inputs' (1 sentence)
"pattern_hint": a 2-to-4 line Python code pattern demonstrating the exact safe idiom

Task: {task_prompt}

Failed Code:
{failed_code[:1500]}

Pytest Traceback:
{failed_traceback[:1200]}
"""
    raw = ""
    source = "local"

    if exhausted_retries:
        try:
            frontier_raw, frontier_source = call_frontier_critic(critic_prompt)
            if frontier_raw:
                raw = frontier_raw
                source = frontier_source
        except Exception as e:
            print(f"    [WARN] Frontier critic failed ({e}), falling back to local Ollama.")

    if not raw:
        raw = call_ollama(model, critic_prompt, system="Output valid JSON only. No markdown fences.")

    try:
        cleaned = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(cleaned.group(0)) if cleaned else {}
        return (
            {
                "error_signature": parsed.get("error_signature", "Edge-case parsing/state bug"),
                "root_cause": parsed.get("root_cause", "Failed pytest assertion or exception check."),
                "general_rule": parsed.get(
                    "general_rule",
                    "Use explicit index-based scanning for quoted/escaped tokens and raise ValueError on unclosed quotes or out-of-range values.",
                ),
                "pattern_hint": parsed.get("pattern_hint", ""),
            },
            source,
        )
    except Exception:
        return (
            {
                "error_signature": "Pytest failure",
                "root_cause": failed_traceback.splitlines()[-1][:120] if failed_traceback else "Unknown error",
                "general_rule": "Explicitly handle boundary conditions, escaped quotes, and strict monotonicity checks.",
                "pattern_hint": "",
            },
            source,
        )


def format_rules_block(rules: List[Dict], tags: List[str]) -> str:
    if not rules:
        return ""
    lines = []
    for r in rules:
        lines.append(f"- [{r['error_signature']}] {r['general_rule']}")
        if r.get("pattern_hint"):
            lines.append(f"  Pattern:\n  ```python\n  {r['pattern_hint'].strip()}\n  ```")
    return f"\n\n### Relevant Past Lessons ({', '.join(tags)}):\n" + "\n".join(lines) + "\n"


def run_benchmark(
    model: str,
    tasks: List[Dict],
    memory: FailureMemory,
    use_memory: bool,
    learn_from_failures: bool,
    max_retries: int = 3,
    show_tracebacks: bool = False,
    dual_track: bool = False,
):
    passed_first_try = 0
    passed_eventually = 0

    for task in tasks:
        last_error = ""
        last_code = ""
        passing_code = None

        for attempt in range(1, max_retries + 1):
            active_memory = use_memory and (not dual_track or attempt > 1)
            rules = memory.get_relevant_rules(task_tags=task.get("tags", []), limit=5) if active_memory else []
            rules_block = format_rules_block(rules, task.get("tags", []))
            retry_note = f"\n\nPrevious attempt failed with:\n{last_error}\nFix the bug." if last_error else ""
            full_prompt = (
                f"{task['prompt']}{rules_block}{retry_note}\n\n"
                "Return ONLY the complete Python code inside a ```python``` block."
            )
            _bucket = classify_task(task["prompt"])
            _arm_id = select_arm(_bucket, epsilon=0.15)
            _model = ARMS[_arm_id]["model"]
            _t0 = time.perf_counter()
            raw_reply = call_ollama(_model, full_prompt, system="You are an expert Python engineer.")
            code = extract_python_code(raw_reply)
            ok, output = run_pytest_sandbox(code, task["test_code"])
            _latency = time.perf_counter() - _t0
            _err = "" if ok else (output.splitlines()[-1][:80] if output else "FAIL")
            log_outcome(
                task_id=task["id"],
                task_bucket=_bucket,
                arm_id=_arm_id,
                attempt_num=attempt,
                passed=ok,
                latency_sec=_latency,
                tokens_used=len(raw_reply) // 4,
                error_type=_err,
            )

            if ok:
                passing_code = code
                if attempt == 1:
                    passed_first_try += 1
                passed_eventually += 1
                tag_info = f" [rules:{len(rules)}]" if active_memory else (" [cold]" if dual_track else "")
                print(f"  [PASS] {task['id']} (attempt {attempt}){tag_info}")
                break
            else:
                last_error = output
                last_code = code
                print(f"  [FAIL] {task['id']} (attempt {attempt}/{max_retries})")

        if not passing_code and show_tracebacks:
            print(f"    --- Traceback for {task['id']} ---")
            print("\n".join("    " + line for line in last_error.splitlines()[:18]))

        if learn_from_failures and last_error:
            exhausted = passing_code is None
            lesson, critic_source = extract_lesson(model, task["prompt"], last_code, last_error, exhausted)
            lesson_id = memory.add_lesson(
                error_signature=lesson["error_signature"],
                root_cause=lesson["root_cause"],
                general_rule=lesson["general_rule"],
                pattern_hint=lesson["pattern_hint"],
                tags=task.get("tags", []),
                task_id=task["id"],
                test_code=task["test_code"],
                passing_code=passing_code,
                critic_source=critic_source,
            )
            print(f"    -> Saved lesson {lesson_id} [{critic_source}] tags={task.get('tags', [])}: {lesson['general_rule']}")

    total = len(tasks)
    print(f"\nSummary: {passed_first_try}/{total} first-try pass | {passed_eventually}/{total} total pass\n")


def main():
    parser = argparse.ArgumentParser(description="Project Evolve v0.3 Runner")
    parser.add_argument("--model", default="qwen2.5-coder:7b", help="Ollama model name")
    parser.add_argument(
        "--mode",
        choices=["baseline", "train", "eval", "dual", "inspect", "export"],
        required=True,
    )
    args = parser.parse_args()

    memory = FailureMemory()

    if args.mode == "baseline":
        print(f"=== v0.3 BASELINE (Cold Start Holdout) using {args.model} ===")
        run_benchmark(args.model, HOLDOUT_TASKS, memory, use_memory=False, learn_from_failures=False)
    elif args.mode == "train":
        print(f"=== v0.3 EVOLUTION TRAIN LOOP using {args.model} ===")
        run_benchmark(args.model, TRAIN_TASKS, memory, use_memory=True, learn_from_failures=True)
    elif args.mode == "eval":
        print(f"=== v0.3 EVOLVED HOLDOUT EVAL (Code-Pattern Memory) using {args.model} ===")
        run_benchmark(args.model, HOLDOUT_TASKS, memory, use_memory=True, learn_from_failures=False)
    elif args.mode == "dual":
        print(f"=== v0.4 DUAL-TRACK EVAL (Attempt 1 Cold -> Retry w/ Memory) using {args.model} ===")
        run_benchmark(args.model, HOLDOUT_TASKS, memory, use_memory=True, learn_from_failures=False, dual_track=True)
    elif args.mode == "inspect":
        print(f"=== v0.3 INSPECT HOLDOUT TRACEBACKS using {args.model} ===")
        run_benchmark(args.model, HOLDOUT_TASKS, memory, use_memory=True, learn_from_failures=False, show_tracebacks=True)
    elif args.mode == "export":
        count = memory.export_json("lessons_export.json")
        print(f"Exported {count} active verified lessons to lessons_export.json")


if __name__ == "__main__":
    main()
