from failure_memory import FailureMemory
from tasks import HOLDOUT_TASKS
from runner import call_ollama, extract_python_code, run_pytest_sandbox, format_rules_block

model = "qwen2.5-coder:7b"
memory = FailureMemory()
targets = [t for t in HOLDOUT_TASKS if t["id"] in ("holdout_01_duration_parser", "holdout_04_kv_parser")]

for task in targets:
    print(f"\n=== Decomposed (Plan -> Audit -> Code) on {task['id']} ===")
    rules = memory.get_relevant_rules(task_tags=task.get("tags", []), limit=5)
    rules_block = format_rules_block(rules, task.get("tags", []))

    draft_prompt = (
        f"{task['prompt']}{rules_block}\n\n"
        "Step 1: Briefly list every edge case and exception requirement.\n"
        "Step 2: Write the complete Python implementation inside a ```python``` block."
    )
    draft_reply = call_ollama(model, draft_prompt, system="You are an expert Python engineer.")
    draft_code = extract_python_code(draft_reply)

    audit_prompt = (
        f"You are auditing a Python function against this specification:\n{task['prompt']}\n\n"
        f"Draft code:\n```python\n{draft_code}\n```\n\n"
        "Check EVERY edge case carefully:\n"
        "- Empty strings / whitespace\n"
        "- Duplicate units or malformed tokens\n"
        "- Negative numbers or unknown characters\n"
        "- Unclosed quotes or escaped quotes (\\\")\n"
        "- Non-matching garbage left between/after regex matches\n\n"
        "Fix any bug you find and output ONLY the final corrected Python code inside a ```python``` block."
    )
    final_reply = call_ollama(model, audit_prompt, system="You are a strict Python code reviewer.")
    final_code = extract_python_code(final_reply)

    ok_draft, _ = run_pytest_sandbox(draft_code, task["test_code"])
    ok_final, tb_final = run_pytest_sandbox(final_code, task["test_code"])

    print(f"  Draft result : {'PASS' if ok_draft else 'FAIL'}")
    print(f"  Audited result: {'PASS' if ok_final else 'FAIL'}")
    if not ok_final:
        print("  --- Final Traceback ---")
        print("\n".join("  " + line for line in tb_final.splitlines()[:14]))
