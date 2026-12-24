from __future__ import annotations
import argparse
from pathlib import Path

from failure_memory import FailureMemory
from runner import (
    call_ollama,
    extract_lesson,
    extract_python_code,
    format_rules_block,
    run_pytest_sandbox,
)


PEER_DB = "peer_memory.db"  # lessons accepted from connected nodes


def solve_file(
    prompt: str,
    test_path: str,
    out_path: str,
    model: str,
    tags: list[str],
    max_retries: int,
    learn: bool,
    db_path: str,
    context_paths: list[str] | None = None,
):
    test_code = Path(test_path).read_text(encoding="utf-8")
    memory = FailureMemory(db_path=db_path)

    context_chunks = []
    for cp in (context_paths or []):
        cpath = Path(cp)
        if cpath.exists():
            snippet = cpath.read_text(encoding="utf-8")[:6000]
            context_chunks.append(f"### Context file: {cpath.name}\n```python\n{snippet}\n```")
    context_block = ("\n\n" + "\n\n".join(context_chunks)) if context_chunks else ""


    last_code = ""
    last_error = ""

    for attempt in range(1, max_retries + 1):
        use_memory = attempt > 1
        rules = memory.get_relevant_rules(task_tags=tags, limit=5) if use_memory else []
        peer_rules = []
        if use_memory and len(rules) < 5 and Path(PEER_DB).exists():
            peer_rules = FailureMemory(db_path=PEER_DB).get_relevant_rules(task_tags=tags, limit=5 - len(rules))
        rules_block = format_rules_block(rules + peer_rules, tags)

        error_block = (
            f"\n\nPrevious attempt failed pytest with:\n```text\n{last_error[:1500]}\n```\n"
            f"Fix the issue carefully."
            if last_error
            else ""
        )

        full_prompt = (
            f"{prompt}{context_block}{rules_block}{error_block}\n\n"
            "Do NOT include top-level print() calls or example tests.\n"
            "Return ONLY Python code inside a ```python``` block."
        )

        mode_label = f"rules:{len(rules)}+{len(peer_rules)} from other nodes" if use_memory else "cold"
        print(f"  [Attempt {attempt}/{max_retries}] ({mode_label}) calling {model}...")
        raw = call_ollama(model, full_prompt, system="You are an expert Python engineer.")
        code = extract_python_code(raw)
        ok, tb = run_pytest_sandbox(code, test_code)

        if ok:
            if use_memory and rules:
                memory.record_outcome([r["id"] for r in rules], helped=True)
            print(f"  [PASS] Attempt {attempt}/{max_retries} ({mode_label})")
            if out_path:
                Path(out_path).write_text(code.strip() + "\n", encoding="utf-8")
                print(f"  -> Wrote verified solution to {out_path}")
            return True

        if use_memory and rules:
            memory.record_outcome([r["id"] for r in rules], helped=False)
        print(f"  [FAIL] Attempt {attempt}/{max_retries}")
        last_code = code
        last_error = tb

    print("\n--- Final Traceback ---")
    print("\n".join(last_error.splitlines()[:18]))

    if learn:
        print("\n[Meta-Critic] All local attempts failed; extracting lesson...")
        lesson, source = extract_lesson(model, prompt, last_code, last_error, exhausted_retries=True)
        lid = memory.add_lesson(
            error_signature=lesson["error_signature"],
            root_cause=lesson["root_cause"],
            general_rule=lesson["general_rule"],
            pattern_hint=lesson.get("pattern_hint", ""),
            tags=tags,
            task_id=Path(test_path).stem,
            test_code=test_code,
            passing_code=None,
            critic_source=source,
        )
        print(f"  -> Saved lesson {lid} [{source}]: {lesson['general_rule']}")

    return False


def main():
    parser = argparse.ArgumentParser(description="Project Evolve CLI: Local-first self-improving coder")
    parser.add_argument("--prompt", required=True, help="Task specification")
    parser.add_argument("--test", required=True, help="Path to pytest file (imports from `solution`)")
    parser.add_argument("--out", default=None, help="Where to save passing solution.py")
    parser.add_argument("--model", default="qwen2.5-coder:14b", help="Local Ollama model")
    parser.add_argument("--tags", default="parsing,validation", help="Comma-separated domain tags")
    parser.add_argument("--retries", type=int, default=3, help="Max attempts")
    parser.add_argument("--learn", action="store_true", help="Invoke Meta-Critic on final failure")
    parser.add_argument("--db", default="evolve_memory.db", help="Failure memory SQLite path")
    parser.add_argument("--context", default="", help="Comma-separated paths to context files")
    args = parser.parse_args()

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    context_paths = [c.strip() for c in args.context.split(",") if c.strip()]
    solve_file(args.prompt, args.test, args.out, args.model, tags, args.retries, args.learn, args.db, context_paths)


if __name__ == "__main__":
    main()
