import argparse
import hashlib
import json
from pathlib import Path

from failure_memory import FailureMemory
from p2p import proof_passes, sandbox_ready


def verify_and_import(json_path: str, db_path: str = "peer_memory.db"):
    source = Path(json_path)
    if not source.exists():
        print(f"[ERROR] File not found: {json_path}")
        return

    lessons = json.loads(source.read_text(encoding="utf-8"))
    peer_memory = FailureMemory(db_path=db_path)

    imported = 0
    unverified_but_hashed = 0
    rejected = 0

    for item in lessons:
        if "error_signature" not in item or "general_rule" not in item:
            print(f"  [SKIP] {item.get('id')} — no runnable proof (saved through the MCP server)")
            continue
        expected_id = FailureMemory._make_id(item["error_signature"], item["general_rule"])
        if item.get("id") != expected_id:
            print(f"  [REJECT] {item.get('id')} — SHA-256 ID mismatch (tampered rule)")
            rejected += 1
            continue

        bundle = item.get("proof_bundle") or {}
        test_code = bundle.get("test_code", "")
        passing_code = bundle.get("passing_code")

        if test_code:
            actual_test_hash = hashlib.sha256(test_code.encode("utf-8")).hexdigest()[:16]
            if item.get("verified_by_test_hash") and actual_test_hash != item["verified_by_test_hash"]:
                print(f"  [REJECT] {item['id']} — test_hash mismatch (tampered proof)")
                rejected += 1
                continue

        # Never run another node's code outside the locked-down sandbox.
        if passing_code and test_code and sandbox_ready():
            ok = proof_passes({"passing_code": passing_code, "test_code": test_code})
            if not ok:
                print(f"  [REJECT] {item['id']} — proof_bundle failed local pytest verification")
                rejected += 1
                continue
            status = "active"
            imported += 1
            print(f"  [VERIFIED] {item['id']} [{item.get('critic_source', 'unknown')}] — passed local pytest sandbox")
        else:
            status = "unverified"
            unverified_but_hashed += 1
            print(f"  [QUARANTINED] {item['id']} — valid hash, but its test wasn't run here")

        peer_memory.add_lesson(
            error_signature=item["error_signature"],
            root_cause=item["root_cause"],
            general_rule=item["general_rule"],
            pattern_hint=item.get("pattern_hint", ""),
            tags=item.get("tags", []),
            task_id=item.get("task_id", ""),
            test_code=test_code,
            passing_code=passing_code,
            critic_source=item.get("critic_source", "peer"),
            status=status,
        )

    print(f"\nSync summary -> {db_path}: {imported} verified & active | {unverified_but_hashed} quarantined | {rejected} rejected")


def main():
    parser = argparse.ArgumentParser(description="Project Evolve P2P Lesson Verifier & Sync")
    parser.add_argument("--input", default="lessons_export.json", help="Peer lessons JSON file")
    parser.add_argument("--target-db", default="peer_memory.db", help="Receiving node SQLite DB")
    args = parser.parse_args()
    verify_and_import(args.input, args.target_db)


if __name__ == "__main__":
    main()
