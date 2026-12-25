"""Automatic test for a clean Mac: install, set up, talk to the model, restart, remove. python3 mac/try.py <the installer .app>"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RUN = str(Path(sys.argv[1]).resolve() / "Contents/MacOS/install")
URL = "http://127.0.0.1:8765"
MODEL = "qwen2.5-coder:1.5b"  # the smallest listed one, to keep the test quick
SUPPORT = Path.home() / "Library/Application Support/Evolve AI"


def api(path, body=None):
    req = urllib.request.Request(URL + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def ok(what, good, detail=""):
    print(("PASS  " if good else "FAIL  ") + what, "" if good else detail, flush=True)
    if not good:
        for log in (Path.home() / "Library/Logs/Evolve AI.log", SUPPORT / "app/engine/engine.log"):
            if log.exists():
                print(f"\n--- {log.name}\n{log.read_text(errors='replace')[-6000:]}")
        sys.exit(1)


def until(check, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if check():
                return True
        except OSError:
            pass
        time.sleep(2)
    return False


p = subprocess.run([RUN, "--yes", "--model", MODEL], capture_output=True, text=True, timeout=300)
ok("the installer finishes", p.returncode == 0, p.stderr)
ok("Evolve answers", until(lambda: api("/api/service").get("background"), 30))
ok("setup ends well", until(lambda: api("/api/setup")["state"] != "running", 1500) and api("/api/setup")["state"] == "done", api("/api/setup"))
ok("this computer is active", api("/api/node")["active"])
ok("code tests run", api("/api/node/check", {"check": "sandbox"})["ok"], api("/api/node/check", {"check": "sandbox"}))
ok("it downloaded its own engine", any((SUPPORT / "app/engine").glob("*/ollama")))
reply = api("/api/chat", {"model": MODEL, "messages": [{"role": "user", "content": "Say hello."}]})
ok("the model replies", bool(reply.get("reply")), reply)
ok("the lesson sandbox blocks files and network", subprocess.run([str(SUPPORT / "python/bin/python3.13"), "-c",
    "import p2p, sys; sys.exit(0 if p2p.sandbox_ready() else 1)"], cwd=SUPPORT / "app").returncode == 0)
python, service = str(SUPPORT / "python/bin/python3.13"), str(SUPPORT / "app/evolve_service.py")
subprocess.run([python, service, "restart"], check=True)
ok("everything comes back after a restart", until(lambda: api("/api/models")["ollama"] == "running", 60))
subprocess.run([RUN, "--yes"], check=True, timeout=300)
ok("installing again keeps it active", until(lambda: api("/api/node")["active"], 30))
subprocess.run([RUN, "--remove"], check=True, timeout=120)
time.sleep(5)
ok("remove stops Evolve and its engine", subprocess.run(["pgrep", "-f", "Evolve AI/app"], capture_output=True).returncode == 1)
ok("remove keeps the settings", (SUPPORT / "app/node_identity.json").exists())
print("All good.")
