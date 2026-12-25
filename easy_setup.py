"""One-click setup: after "Accept and start", fetch what this computer needs, check it, and switch Evolve on.

Models run through Ollama. If this Mac doesn't have it, the exact release below is downloaded into Evolve's own
folder. Nothing is unpacked or run unless its SHA-256 matches.
"""
import hashlib
import json
import os
import platform
import shutil
import ssl
import subprocess
import tarfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

import node_setup

ENGINE_VERSION = "0.40.26"
ENGINE_URL = f"https://github.com/ollama/ollama/releases/download/v{ENGINE_VERSION}/ollama-darwin.tgz"
ENGINE_SHA256 = "9398294c675959cbe0e01aa87682dc01efd36a38d307eaa7ce1ba4bae040ab3c"
ENGINE_BYTES = 199_141_603
ENGINE_DIR = node_setup.BASE_DIR / "engine"
STARTERS = ("gemma4:12b", "qwen2.5-coder:7b", "qwen3.5:2b", "qwen2.5-coder:1.5b")  # tried in this order, the first that runs well here


class Stopped(Exception):
    pass


# ---------- engine ----------
def engine_binary() -> Optional[Path]:
    path = ENGINE_DIR / ENGINE_VERSION / "ollama"
    return path if path.is_file() else None


def can_fetch_engine() -> bool:
    return platform.system() == "Darwin"


_engine_lock = threading.Lock()
_engine_on = False


def _keep_engine_running(binary: Path) -> None:
    while True:
        if node_setup.installed_models() is None:
            with open(ENGINE_DIR / "engine.log", "ab") as log:
                # Same process group as Evolve on purpose: when Evolve stops, macOS stops this too.
                p = subprocess.Popen([str(binary), "serve"], stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            p.wait()
        time.sleep(5)


def run_engine() -> bool:
    """Start Evolve's own copy of Ollama and keep it running. False when there isn't one."""
    global _engine_on
    binary = engine_binary()
    if not binary:
        return False
    with _engine_lock:
        if not _engine_on:
            _engine_on = True
            threading.Thread(target=_keep_engine_running, args=(binary,), daemon=True).start()
    return True


def _tls() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _fetch_engine(job: Dict) -> None:
    ENGINE_DIR.mkdir(exist_ok=True)
    archive, unpacked = ENGINE_DIR / "download.tgz", ENGINE_DIR / "unpacked"
    shutil.rmtree(unpacked, ignore_errors=True)
    try:
        digest, done = hashlib.sha256(), 0
        with urllib.request.urlopen(ENGINE_URL, timeout=60, context=_tls()) as r, open(archive, "wb") as f:
            while block := r.read(1 << 20):
                if job["cancel"]:
                    raise Stopped
                done += len(block)
                if done > ENGINE_BYTES:
                    break
                digest.update(block)
                f.write(block)
                job["engine_bytes"] = done
        if done != ENGINE_BYTES or digest.hexdigest() != ENGINE_SHA256:
            raise ValueError("The download didn't arrive complete, so it wasn't used. Please try again.")
        with tarfile.open(archive) as t:
            t.extractall(unpacked, filter="data")
        target = ENGINE_DIR / ENGINE_VERSION
        shutil.rmtree(target, ignore_errors=True)
        os.replace(unpacked, target)
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(unpacked, ignore_errors=True)


def _engine_ready(job: Dict) -> None:
    if node_setup.installed_models() is not None:
        return
    if node_setup.ollama_state(None) == "missing":
        if not can_fetch_engine():
            raise ValueError("Ollama isn't installed on this computer. Get it from ollama.com, open it, then try again.")
        job["step"] = "engine"
        _fetch_engine(job)
    job["step"] = "starting"
    node_setup.start_ollama()
    for _ in range(120):
        if job["cancel"]:
            raise Stopped
        if node_setup.installed_models() is not None:
            return
        time.sleep(0.5)
    raise ValueError("The AI engine didn't start. Restart this computer, then try again.")


# ---------- model ----------
def usable_model(models: Optional[List[Dict]]) -> Optional[str]:
    """A model that is already on this computer, if there is one."""
    names = [m["name"] for m in models or [] if m["size_gb"] and not m["name"].startswith("bge-m3")
             and not m["name"].endswith("cloud")]
    return next((s for s in STARTERS if s in names), names[0] if names else None)


def plan() -> Dict:
    """What "Accept and start" would do on this computer."""
    models = node_setup.installed_models()
    engine = models is None and node_setup.ollama_state(None) == "missing"
    have = usable_model(models)
    hw = node_setup.hardware_report()
    listed = {m["id"]: m for m in hw["models"]}
    pick, problem = None, ""
    if not have:
        order = [listed[s] for s in STARTERS if s in listed]
        pick = next((m for m in order if m["rating"] == "good"), None) or next((m for m in reversed(order) if m["rating"] == "slow"), None)
        if not pick and any(m["rating"] == "no_disk" for m in order):
            problem = "This computer needs more free disk space, at least 7 GB. Free some space, then try again."
        elif not pick:
            problem = "This computer doesn't have enough memory to run an AI model well."
    if engine and not can_fetch_engine():
        problem = "Models run through Ollama, a free app that isn't on this computer yet."
    return {
        "model": have or (pick["id"] if pick else ""), "model_name": listed.get(have or (pick or {}).get("id"), {}).get("name", have or ""),
        "have_model": bool(have), "engine": engine, "problem": problem, "slow": bool(pick and pick["rating"] == "slow"),
        "download_gb": round((pick["size_gb"] if pick else 0) + (ENGINE_BYTES / 1e9 if engine else 0), 1),
    }


# ---------- the whole setup ----------
_job: Optional[Dict] = None
_job_lock = threading.Lock()


def _say_hello(model: str) -> None:
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": "Reply with one short greeting."}],
                       "stream": False, "options": {"num_predict": 200}}).encode("utf-8")
    req = urllib.request.Request(node_setup.ollama_url() + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        message = json.loads(r.read()).get("message") or {}
    if not (message.get("content") or message.get("thinking")):
        raise ValueError("The AI model didn't answer. Please try again.")


def _work(job: Dict, wanted: str, db_path: str) -> None:
    try:
        _engine_ready(job)
        have = {m["name"] for m in node_setup.installed_models() or []}
        model = wanted if wanted in have else (wanted or usable_model(node_setup.installed_models()))
        if not model:
            p = plan()
            if not p["model"]:
                raise ValueError(p["problem"])
            model = p["model"]
        job["model"] = model
        if model not in have:
            job["step"] = "model"
            node_setup.start_pull(model)
            while True:
                pull = node_setup.pull_state(model)
                job["model_bytes"], job["model_total"] = pull["done_bytes"], pull["total_bytes"] or job["model_total"]
                if pull["state"] == "done":
                    break
                if pull["state"] == "error":
                    raise ValueError("The download stopped. Check your internet connection, then try again. It continues where it left off.")
                if job["cancel"]:
                    node_setup.cancel_pull(model)
                    raise Stopped
                time.sleep(0.4)
        job["step"] = "checking"
        storage = node_setup.check_storage(db_path)
        if not storage["ok"]:
            raise ValueError(storage["detail"])
        job["code_tests"] = node_setup.check_sandbox()["ok"]
        _say_hello(model)
        if job["cancel"]:
            raise Stopped
        node_setup.activate_node("", db_path)
        job["state"] = "done"
    except Stopped:
        job["state"] = "stopped"
    except Exception as e:
        print(f"Setup stopped at {job['step']}: {e!r}")
        plain = isinstance(e, ValueError) and not isinstance(e, (json.JSONDecodeError, UnicodeError))
        job.update(state="error", error=str(e) if plain else {
            "engine": "The download stopped. Check your internet connection, then try again.",
            "checking": "The AI model didn't answer. Please try again.",
        }.get(job["step"], "Something went wrong. Please try again."))


def start(model: str, db_path: str) -> Dict:
    global _job
    with _job_lock:
        if _job and _job["state"] == "running":
            return status()
        listed = {m["id"]: m for m in node_setup.model_list.models() if not m.get("cloud")}
        if model and model not in listed:
            raise ValueError("That model isn't in the Evolve list.")
        now = plan()
        if now["problem"] and not model:
            raise ValueError(now["problem"])
        size = listed.get(model or now["model"], {}).get("size_gb", 0)
        _job = {"state": "running", "step": "starting", "model": model or now["model"], "error": "", "cancel": False, "code_tests": None,
                "engine_bytes": 0, "engine_total": ENGINE_BYTES if now["engine"] else 0,
                "model_bytes": 0, "model_total": 0 if now["have_model"] and not model else int(size * 1e9)}
        threading.Thread(target=_work, args=(_job, model, db_path), daemon=True).start()
    return status()


def stop() -> Dict:
    if _job and _job["state"] == "running":
        _job["cancel"] = True
    return status()


def status() -> Dict:
    if not _job:
        return {"state": "none"}
    j = _job
    return {k: j[k] for k in ("state", "step", "model", "error", "code_tests")} | {
        "done_bytes": j["engine_bytes"] + j["model_bytes"], "total_bytes": j["engine_total"] + j["model_total"]}
