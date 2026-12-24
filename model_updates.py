"""Update an installed model safely: keep the old version, download the new one, test both, let the user decide."""
import json
import threading
import urllib.error
import urllib.request
from typing import Dict, Optional

from node_setup import _pull_worker, installed_models, ollama_url

SUFFIX = "-evolve-previous"
_jobs: Dict[str, Dict] = {}
_lock = threading.Lock()


def backup_name(name: str) -> str:
    return (name if ":" in name else name + ":latest") + SUFFIX


def _call(path: str, body: Dict, method: str = "POST", timeout: int = 60) -> bytes:
    req = urllib.request.Request(ollama_url() + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _digest(name: str) -> Optional[str]:
    return next((m["digest"] for m in installed_models() or [] if m["name"] == name), None)


def _run_test(code: str, test: str) -> bool:
    import p2p
    from runner import run_pytest_sandbox
    if p2p.sandbox_ready():
        return p2p.proof_passes({"passing_code": code, "test_code": test})
    return run_pytest_sandbox(code, test)[0]


def score(name: str, job: Dict, key: str) -> None:
    """Give the model a few fixed coding tasks and count how many pass their tests."""
    from runner import extract_python_code
    from tasks import TRAIN_TASKS
    tasks = TRAIN_TASKS[:6]
    job[key] = [0, 0, len(tasks)]  # passed, finished, total
    for t in tasks:
        try:
            reply = json.loads(_call("/api/generate", {
                "model": name, "prompt": t["prompt"] + "\n\nReturn ONLY the complete Python code inside a ```python``` block.",
                "system": "You are an expert Python engineer.", "stream": False, "options": {"temperature": 0, "seed": 7},
            }, timeout=300))["response"]
            job[key][0] += _run_test(extract_python_code(reply), t["test_code"])
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{name} couldn't run: {e.read().decode('utf-8', errors='replace')[:200]}") from e
        except TimeoutError:
            pass  # too slow counts as not passed
        except Exception as e:
            if type(e).__name__ != "TimeoutExpired":
                raise
        job[key][1] += 1


def _work(name: str, job: Dict) -> None:
    old, backup = _digest(name), backup_name(name)
    try:
        if _digest(backup) is None:
            _call("/api/copy", {"source": name, "destination": backup})
        pull = {"state": "running", "step": "checking", "done_bytes": 0, "total_bytes": 0, "error": "", "cancel": False}
        job["pull"] = pull
        _pull_worker(name, pull)
        if pull["state"] != "done":
            raise RuntimeError(pull["error"] or "The download was stopped")
        if _digest(name) == old:
            remove_backup(name)
            job.update(state="same")
            return
        job["step"] = "testing"
        score(backup, job, "old")
        score(name, job, "new")
        job["state"] = "done"
    except Exception as e:
        job.update(state="error", error=str(e) or "The update failed.")


def start(name: str) -> None:
    if _digest(name) is None:
        raise ValueError("That model isn't installed.")
    with _lock:
        if any(j["state"] == "running" for j in _jobs.values()):
            raise ValueError("Another update is still running.")
        job = {"state": "running", "step": "downloading", "error": ""}
        _jobs[name] = job
    threading.Thread(target=_work, args=(name, job), daemon=True).start()


def _busy(name: str) -> None:
    if _jobs.get(name, {}).get("state") == "running":
        raise ValueError("Wait for the update to finish.")


def remove_backup(name: str) -> None:
    if _digest(backup_name(name)):
        _call("/api/delete", {"model": backup_name(name)}, method="DELETE")


def keep(name: str) -> None:
    _busy(name)
    remove_backup(name)
    _jobs.pop(name, None)


def go_back(name: str) -> None:
    _busy(name)
    if _digest(backup_name(name)) is None:
        raise ValueError("There is no previous version to go back to.")
    _call("/api/copy", {"source": backup_name(name), "destination": name})
    remove_backup(name)
    _jobs.pop(name, None)


def remove(name: str) -> None:
    """Delete an installed model, and any saved previous version of it, from this computer."""
    from node_setup import _pulls
    _busy(name)
    if _pulls.get(name, {}).get("state") == "running":
        raise ValueError("This model is still downloading. Cancel the download first.")
    models = installed_models()
    if models is None:
        raise ValueError("Ollama isn't running on this computer.")
    names = {m["name"] for m in models}
    if name not in names or name.endswith(SUFFIX):
        raise ValueError("That model isn't installed.")
    try:
        _call("/api/generate", {"model": name, "keep_alive": 0}, timeout=20)  # unload it, or its disk space stays in use
    except OSError:
        pass
    try:
        for n in (backup_name(name), name):
            if n in names:
                _call("/api/delete", {"model": n}, method="DELETE")
    except OSError as e:
        raise ValueError("Ollama couldn't remove this model. Try again, or restart Ollama first.") from e
    if name in {m["name"] for m in installed_models() or []}:
        raise ValueError("Ollama still lists this model. Restart Ollama, then try again.")
    _jobs.pop(name, None)
    _pulls.pop(name, None)


def jobs() -> Dict[str, Dict]:
    return {n: {k: ({a: b for a, b in v.items() if a != "cancel"} if k == "pull" else v) for k, v in dict(j).items()} for n, j in list(_jobs.items())}
