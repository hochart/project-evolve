"""What is using this computer right now, for the plain-language explanations on the "This computer" page."""
import json
import os
import re
import subprocess
import sys
import urllib.request
from typing import Dict, List

from node_setup import ollama_url

MAC = sys.platform == "darwin"
OPEN = {"activity": ["-a", "Activity Monitor"], "storage": ["x-apple.systempreferences:com.apple.settings.Storage"],
        "login": ["x-apple.systempreferences:com.apple.LoginItems-Settings.extension"]}


def _out(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _name(path: str) -> str:
    """The app a program belongs to, or '' for parts of the system."""
    app = re.search(r"/([^/]+)\.app/", path + "/")
    if app:
        return "" if path.startswith(("/System/Library/CoreServices", "/System/Library/PrivateFrameworks")) else app.group(1)
    base = path.rsplit("/", 1)[-1]
    if "VirtualMachine" in base:
        return "A virtual machine"
    if re.match(r"(?i)python", base):
        return "Python, which runs Evolve"
    if "ollama" in base.lower():
        return "Ollama"
    return "" if not path.startswith("/") or path.startswith(("/System/", "/usr/", "/sbin/", "/bin/", "/Library/", "/lib")) else base


def apps() -> List[Dict]:
    cores, found = os.cpu_count() or 1, {}
    for line in _out("ps", "-axo", "rss=,pcpu=,comm=").splitlines():
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        name = _name(parts[2].strip())
        try:
            rss, cpu = int(parts[0]), float(parts[1].replace(",", "."))
        except ValueError:
            continue
        if name:
            a = found.setdefault(name, {"name": name, "gb": 0.0, "cpu": 0.0})
            a["gb"] += rss / 1024 ** 2
            a["cpu"] += cpu / cores
    return [{"name": a["name"], "gb": round(a["gb"], 1), "cpu": round(a["cpu"], 1)} for a in found.values()]


def loaded() -> List[Dict]:
    """Models Ollama is keeping in memory at the moment."""
    try:
        with urllib.request.urlopen(ollama_url() + "/api/ps", timeout=3) as r:
            return [{"name": m["name"], "gb": round(m.get("size", 0) / 1e9, 1)} for m in json.loads(r.read()).get("models") or []]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def details() -> Dict:
    every = apps()
    pressure, swap = "", 0.0
    if MAC:
        pressure = {"1": "normal", "2": "tight", "4": "critical"}.get(_out("sysctl", "-n", "kern.memorystatus_vm_pressure_level").strip(), "")
        m = re.search(r"used = ([\d.,]+)M", _out("sysctl", "-n", "vm.swapusage"))
        swap = round(float(m.group(1).replace(",", ".")) / 1024, 1) if m else 0.0
    return {"mac": MAC, "pressure": pressure, "swap_gb": swap, "loaded": loaded(),
            "memory": sorted((a for a in every if a["gb"] >= .3), key=lambda a: -a["gb"])[:4],
            "cpu": sorted((a for a in every if a["cpu"] >= 1), key=lambda a: -a["cpu"])[:4]}


def free_models() -> None:
    for m in loaded():
        req = urllib.request.Request(ollama_url() + "/api/generate", data=json.dumps({"model": m["name"], "keep_alive": 0}).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=20).read()
        except OSError as e:
            raise ValueError("Ollama didn't free it. Try again when Evolve has finished answering.") from e


def show(what: str) -> None:
    if not MAC or what not in OPEN:
        raise ValueError("That isn't available on this computer.")
    subprocess.Popen(["open", *OPEN[what]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
