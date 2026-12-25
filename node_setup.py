"""First-run setup: what this computer can run, model downloads, and node activation."""
import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import model_list

BASE_DIR = Path(__file__).resolve().parent
NODE_FILE = BASE_DIR / "node_identity.json"

def _run(*cmd) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=6).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------- hardware ----------
def _ram_gb() -> float:
    system = platform.system()
    try:
        if system == "Darwin":
            return round(int(_run("sysctl", "-n", "hw.memsize")) / 1024 ** 3, 1)
        if system == "Windows":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "avail", "tpage", "apage", "tvirt", "avirt", "ext")
                ]

            status = Status()
            status.length = ctypes.sizeof(status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return round(status.total / 1024 ** 3, 1)
        return round(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024 ** 3, 1)
    except (ValueError, OSError, AttributeError):
        return 0.0


def _cpu_name() -> str:
    system = platform.system()
    if system == "Darwin":
        return _run("sysctl", "-n", "machdep.cpu.brand_string")
    if system == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def _nvidia():
    best = (None, 0.0)
    for line in _run("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits").splitlines():
        name, _, mib = line.rpartition(",")
        try:
            gb = round(float(mib) / 1024, 1)
        except ValueError:
            continue
        if gb > best[1]:
            best = (name.strip(), gb)
    return best


def _has_battery() -> bool:
    system = platform.system()
    if system == "Darwin":
        return "InternalBattery" in _run("pmset", "-g", "batt")
    if system == "Windows":
        return bool(_run("powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Battery).Name"))
    return any(Path("/sys/class/power_supply").glob("BAT*"))


_specs_lock = threading.Lock()
_specs: Optional[Dict] = None


def _fixed_specs() -> Dict:
    """Specs that can't change while the server runs, read once."""
    global _specs
    with _specs_lock:
        if _specs is None:
            gpu, vram = _nvidia()
            apple = platform.system() == "Darwin" and platform.machine() == "arm64"
            laptop = _has_battery()
            _specs = {
                "os": {"Darwin": "macOS"}.get(platform.system(), platform.system()),
                "arch": platform.machine(),
                "cpu": _cpu_name(),
                "cpu_cores": os.cpu_count() or 1,
                "ram_gb": _ram_gb(),
                "gpu": gpu,
                "vram_gb": vram,
                "apple_silicon": apple,
                "kind": ("Gaming laptop" if laptop else "Gaming or workstation PC") if vram >= 6 else ("Laptop" if laptop else "Desktop"),
            }
        return dict(_specs)


def rate_model(model: Dict, specs: Dict, disk_free_gb: float) -> str:
    """good, slow, no_memory, no_disk or cloud. An estimate: real use depends on context length and other apps."""
    if model.get("cloud"):
        return "cloud"
    need = model["size_gb"] * 1.1 + 1
    ram = specs["ram_gb"]
    if specs["apple_silicon"]:
        fast = ram * 0.75
    elif specs["vram_gb"]:
        fast = specs["vram_gb"]
    else:
        fast = min(ram * 0.6, 6.5)  # processor only: anything bigger answers slowly
    if need > fast and need > ram * 0.8:
        return "no_memory"
    if disk_free_gb < model["size_gb"] + 5:
        return "no_disk"
    return "good" if need <= fast else "slow"


def hardware_report() -> Dict:
    specs = _fixed_specs()
    try:
        disk = round(shutil.disk_usage(Path.home()).free / 1e9, 1)
    except OSError:
        disk = 0.0
    # Labels and field names the previous interface reads.
    old_labels = {"good": "Recommended Fit", "slow": "Tight Fit", "cloud": "Cloud Ready"}
    models = []
    for m in model_list.models():
        rating = rate_model(m, specs, disk)
        m = {**m, "about": m["about"].replace(", the Evolve default", "")}  # the default now follows our office test
        models.append({
            **m, "cloud": bool(m.get("cloud")), "rating": rating, "fit": old_labels.get(rating, "Too Large"),
            "disk_gb": m["size_gb"], "ram_gb": 0 if m.get("cloud") else round(m["size_gb"] * 1.1 + 1),
            "tier": "Ollama Cloud" if m.get("cloud") else "Local",
        })
    good = {m["id"] for m in models if m["rating"] == "good"}
    order = ("gemma4:12b", "qwen2.5-coder:7b", "qwen3.5:2b", "qwen2.5-coder:1.5b")  # by our office test, see brain.py
    return {**specs, "disk_free_gb": disk, "models": models, "recommended": next((i for i in order if i in good), None)}


# ---------- Ollama ----------
def ollama_url() -> str:
    url = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    if "://" not in url:
        url = "http://" + url
    return url.replace("//0.0.0.0", "//127.0.0.1")


def installed_models() -> Optional[List[Dict]]:
    """Models in Ollama, or None when Ollama isn't answering."""
    try:
        with urllib.request.urlopen(ollama_url() + "/api/tags", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return [{"name": (m.get("name") or "").removesuffix(":latest"), "size_gb": round((m.get("size") or 0) / 1e9, 1),
             "digest": (m.get("digest") or "").removeprefix("sha256:")} for m in data.get("models") or []]


def _ollama_app() -> Optional[str]:
    if platform.system() == "Darwin":
        for path in (Path("/Applications/Ollama.app"), Path.home() / "Applications/Ollama.app"):
            if path.exists():
                return str(path)
    return None


def ollama_chat(body: Dict, timeout: int = 300) -> Dict:
    """Ask a local model. Models that can "think" first are told to answer directly, which is far quicker."""
    body = {**body, "stream": False, "think": False}
    while True:
        req = urllib.request.Request(ollama_url() + "/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 400 or "think" not in body:
                raise
            del body["think"]  # some models refuse the setting


def ollama_state(models: Optional[List[Dict]]) -> str:
    if models is not None:
        return "running"
    import easy_setup
    return "stopped" if _ollama_app() or shutil.which("ollama") or easy_setup.engine_binary() else "missing"


def start_ollama() -> None:
    app = _ollama_app()
    cmd = ["open", "-a", app] if app else [shutil.which("ollama") or "", "serve"]
    if not cmd[0]:
        import easy_setup
        if easy_setup.run_engine():
            return
        raise ValueError("Ollama isn't installed on this computer.")
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---------- downloads ----------
_pulls: Dict[str, Dict] = {}
_pull_lock = threading.Lock()


def _pull_worker(name: str, job: Dict) -> None:
    layers: Dict[str, tuple] = {}
    try:
        req = urllib.request.Request(
            ollama_url() + "/api/pull",
            data=json.dumps({"model": name, "stream": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            for line in resp:
                if job["cancel"]:
                    job["state"] = "cancelled"
                    return
                if not line.strip():
                    continue
                msg = json.loads(line)
                if msg.get("error"):
                    raise RuntimeError(msg["error"])
                if msg.get("digest") and msg.get("total"):
                    layers[msg["digest"]] = (msg.get("completed") or 0, msg["total"])
                    job["done_bytes"] = sum(v[0] for v in layers.values())
                    job["total_bytes"] = sum(v[1] for v in layers.values())
                job["step"] = "downloading" if msg.get("digest") else "checking"
                if msg.get("status") == "success":
                    job["state"] = "done"
                    return
        raise RuntimeError("The download stopped before it finished. Install again to continue where it left off.")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:300]
        job.update(state="error", error=body or str(e))
    except (OSError, ValueError, RuntimeError) as e:
        job.update(state="error", error=str(e) or "The download failed.")


def start_pull(name: str) -> None:
    import brain
    if name not in {m["id"] for m in model_list.models()} and not brain.known(name):
        raise ValueError("That model isn't in the Evolve list.")
    if installed_models() is None:
        raise ValueError("Ollama isn't running on this computer.")
    with _pull_lock:
        if _pulls.get(name, {}).get("state") == "running":
            return
        job = {"state": "running", "step": "checking", "done_bytes": 0, "total_bytes": 0, "error": "", "cancel": False}
        _pulls[name] = job
    threading.Thread(target=_pull_worker, args=(name, job), daemon=True).start()


def pull_state(name: str) -> Dict:
    return dict(_pulls.get(name) or {"state": "none", "done_bytes": 0, "total_bytes": 0})


def cancel_pull(name: str) -> None:
    job = _pulls.get(name)
    if job and job["state"] == "running":
        job["cancel"] = True


def models_status() -> Dict:
    import model_updates
    models = installed_models()
    names = {m["name"] for m in models or []}
    listed = {m["id"]: m for m in model_list.models()}
    shown = []
    real = [m["digest"] for m in models or [] if not m["name"].endswith(model_updates.SUFFIX)]
    for m in models or []:
        if m["name"].endswith(model_updates.SUFFIX) or m["name"].startswith("bge-m3"):  # bge-m3 only searches Intra Source, it can't chat
            continue
        shown.append({"name": m["name"], "size_gb": m["size_gb"], "shared": bool(m["digest"]) and real.count(m["digest"]) > 1,
                      "has_previous": model_updates.backup_name(m["name"]) in names,
                      "version": model_list.version_state(listed.get(m["name"], {}), m["digest"])})
    return {
        "ollama": ollama_state(models),
        "models": shown,
        "updates": model_updates.jobs(),
        "pulls": {n: {k: v for k, v in j.items() if k != "cancel"} for n, j in list(_pulls.items())},
    }


# ---------- node ----------
def node_status() -> Dict:
    try:
        node = json.loads(NODE_FILE.read_text(encoding="utf-8"))
        return {"active": True, "node_id": node["node_id"], "name": node.get("name", ""), "activated_at": node["activated_at"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"active": False}


def check_storage(db_path: str) -> Dict:
    """Create the lesson database if needed, and prove this folder can be written to."""
    from failure_memory import FailureMemory
    try:
        with tempfile.NamedTemporaryFile(dir=str(BASE_DIR)):
            pass
        count = len(FailureMemory(db_path=str(BASE_DIR / db_path)).get_telemetry_summary())
        return {"ok": True, "detail": f"{count} lesson{'' if count == 1 else 's'} stored on this computer"}
    except Exception as e:
        return {"ok": False, "detail": f"Can't write to {BASE_DIR}: {e}"}


def check_sandbox() -> Dict:
    """Run one real test the way the Evolve loop does."""
    try:
        from runner import run_pytest_sandbox
        ok, output = run_pytest_sandbox(
            "def add(a, b):\n    return a + b\n",
            "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        )
    except Exception as e:
        ok, output = False, str(e)
    if ok:
        return {"ok": True, "detail": "A sample test ran and passed"}
    if "No module named pytest" in output:
        return {"ok": False, "detail": "pytest is missing. Run: pip install -r requirements.txt"}
    return {"ok": False, "detail": output[-200:] or "The sample test didn't run"}


def activate_node(name: str, db_path: str) -> Dict:
    import p2p
    storage = check_storage(db_path)
    if not storage["ok"]:
        raise ValueError(storage["detail"])
    current = node_status()
    node = {
        "node_id": p2p.node_id(),
        "name": (name or "").strip()[:60],
        "activated_at": current.get("activated_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = NODE_FILE.with_name(NODE_FILE.name + ".tmp")
    tmp.write_text(json.dumps(node, indent=2), encoding="utf-8")
    os.replace(tmp, NODE_FILE)
    return node_status()
