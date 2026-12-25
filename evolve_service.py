"""Run Evolve in the background, without a terminal, and put an Evolve AI icon on this computer.

  python3 evolve_service.py install     start now, and whenever this user logs in
  python3 evolve_service.py uninstall   stop and remove it (chats, lessons and models are kept)
  python3 evolve_service.py open | restart | stop | status
"""
import json
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PORT = 8765
URL = f"http://127.0.0.1:{PORT}"
LABEL = "ai.evolve.node"
HOME = Path.home()
MAC = sys.platform == "darwin"
PLIST = HOME / "Library/LaunchAgents" / f"{LABEL}.plist"
LOG = HOME / "Library/Logs/Evolve AI.log"
MAC_APP = HOME / "Applications/Evolve AI.app"
UNIT = HOME / ".config/systemd/user/evolve-ai.service"
DESKTOP = HOME / ".local/share/applications/evolve-ai.desktop"
PATHS = ["/opt/homebrew/bin", "/usr/local/bin", str(HOME / ".local/bin"), "/usr/bin", "/bin", "/usr/sbin", "/sbin"]


def _run(*cmd, check: bool = False) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if check and p.returncode:
        raise SystemExit(f"This step failed: {' '.join(cmd)}\n{(p.stderr or p.stdout).strip()}")
    return p


def status() -> dict:
    """{} when nothing answers; otherwise what the running server says about itself."""
    try:
        with urllib.request.urlopen(URL + "/api/service", timeout=3) as r:
            return {"running": True, **json.loads(r.read())}
    except urllib.error.HTTPError:
        return {"running": True, "background": False}  # an older version, or one with an access key
    except (OSError, ValueError):
        return {}


def _wait(seconds: int) -> bool:
    for _ in range(seconds * 2):
        if status().get("background"):
            return True
        time.sleep(0.5)
    return False


def _domain() -> str:
    return f"gui/{os.getuid()}"


# ---------- files ----------
def _certificates() -> dict:
    """Python inside the Mac app may not know where this system keeps its web certificates."""
    import ssl
    if ssl.get_default_verify_paths().cafile:
        return {}
    try:
        import certifi
        return {"SSL_CERT_FILE": certifi.where()}
    except ImportError:
        return {}


def plist() -> bytes:
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(BASE_DIR / "node_server.py"), "serve", "--port", str(PORT)],
        "WorkingDirectory": str(BASE_DIR),
        "EnvironmentVariables": {"EVOLVE_SERVICE": "1", "PYTHONUNBUFFERED": "1", "PATH": ":".join(PATHS), **_certificates()},
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 5,
        "ProcessType": "Interactive",
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
    })


def launcher() -> str:
    """The program behind the Mac icon: make sure Evolve is running, then show its window."""
    return f"""#!/bin/bash
URL={URL}
JOB=gui/$(id -u)/{LABEL}
up() {{ /usr/bin/curl -fsS -m 2 -o /dev/null "$URL/health"; }}
if ! up; then
  /bin/launchctl print "$JOB" >/dev/null 2>&1 || /bin/launchctl bootstrap "gui/$(id -u)" {shlex.quote(str(PLIST))}
  /bin/launchctl kickstart "$JOB"
  for _ in $(seq 1 40); do up && break; sleep 0.5; done
fi
if ! up; then
  /usr/bin/osascript -e 'display alert "Evolve AI could not start" message "Details are in Library/Logs/Evolve AI.log in your home folder."'
  exit 1
fi
for b in "Google Chrome" "Microsoft Edge" "Brave Browser"; do
  if [ -d "/Applications/$b.app" ]; then exec /usr/bin/open -na "$b" --args --app="$URL"; fi
done
exec /usr/bin/open "$URL"
"""


def _write(path: Path, data, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    path.chmod(mode)


def write_mac_app() -> None:
    _write(MAC_APP / "Contents/Info.plist", plistlib.dumps({
        "CFBundleName": "Evolve AI", "CFBundleDisplayName": "Evolve AI", "CFBundleIdentifier": "ai.evolve.launcher",
        "CFBundleExecutable": "evolve", "CFBundleIconFile": "evolve", "CFBundlePackageType": "APPL",
        "CFBundleVersion": "1", "CFBundleShortVersionString": "1.0", "LSMinimumSystemVersion": "11.0",
        "LSUIElement": True,
    }))
    _write(MAC_APP / "Contents/MacOS/evolve", launcher(), 0o755)
    _write(MAC_APP / "Contents/Resources/evolve.icns", (BASE_DIR / "icons/evolve.icns").read_bytes())


def unit() -> str:
    q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'
    return f"""[Unit]
Description=Evolve AI

[Service]
ExecStart={q(sys.executable)} {q(BASE_DIR / 'node_server.py')} serve --port {PORT}
Environment=EVOLVE_SERVICE=1 PYTHONUNBUFFERED=1
Environment={q('PATH=' + ':'.join(PATHS))}
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
"""


# ---------- commands ----------
def install() -> None:
    missing = [m for m in ("pytest", "requests", "cryptography") if _run(sys.executable, "-c", f"import {m}").returncode]
    if missing:
        raise SystemExit(f"First run: {sys.executable} -m pip install -r {BASE_DIR / 'requirements.txt'}")
    if not MAC and not (sys.platform.startswith("linux") and shutil.which("systemctl")):
        raise SystemExit("Running in the background works on Mac, and on Linux with systemd. Here, use: python3 node_server.py serve")
    now = status()
    if now.get("running") and not now.get("background"):
        print("Evolve is still running in another Terminal window.\nGo to that window and press Control + C. This will then continue by itself.", flush=True)
        for _ in range(600):
            time.sleep(0.5)
            if not status():
                break
        else:
            raise SystemExit("Evolve is still running there. Stop it, then run this again.")
    if MAC:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        _run("launchctl", "bootout", f"{_domain()}/{LABEL}")
        _write(PLIST, plist())
        write_mac_app()
        for _ in range(10):  # the old copy can take a moment to leave
            p = _run("launchctl", "bootstrap", _domain(), str(PLIST))
            if p.returncode == 0:
                break
            time.sleep(1)
        else:
            raise SystemExit("macOS didn't accept the background service:\n" + (p.stderr or p.stdout).strip())
    else:
        _write(UNIT, unit())
        _write(DESKTOP, f"[Desktop Entry]\nType=Application\nName=Evolve AI\nExec=xdg-open {URL}\nIcon={BASE_DIR / 'icons/evolve.png'}\nCategories=Development;\n")
        _run("systemctl", "--user", "daemon-reload", check=True)
        _run("systemctl", "--user", "enable", "evolve-ai", check=True)
        _run("systemctl", "--user", "restart", "evolve-ai", check=True)
    if not _wait(30):
        raise SystemExit("Evolve was installed but didn't start. Details: " + (str(LOG) if MAC else "journalctl --user -u evolve-ai"))
    print("Evolve is running in the background. You can close Terminal.")
    print("Open it with the Evolve AI icon, in " + ("the Applications folder inside your home folder, or with Spotlight." if MAC else "your app menu."))
    show()


def show() -> None:
    if MAC:
        _run("open", str(MAC_APP)) if MAC_APP.exists() else _run("open", URL)
    elif shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def restart() -> None:
    if MAC:
        _run("launchctl", "kickstart", "-k", f"{_domain()}/{LABEL}", check=True)
    else:
        _run("systemctl", "--user", "restart", "evolve-ai", check=True)
    print("Evolve restarted." if _wait(30) else "Evolve didn't come back. Check the log.")


def stop() -> None:
    if MAC:
        _run("launchctl", "bootout", f"{_domain()}/{LABEL}")
    else:
        _run("systemctl", "--user", "stop", "evolve-ai")
    print("Evolve is stopped. It starts again when you open its icon or log in.")


def uninstall() -> None:
    if MAC:
        _run("launchctl", "bootout", f"{_domain()}/{LABEL}")
        PLIST.unlink(missing_ok=True)
        for f in ("Info.plist", "MacOS/evolve", "Resources/evolve.icns"):
            (MAC_APP / "Contents" / f).unlink(missing_ok=True)
        for d in ("Contents/MacOS", "Contents/Resources", "Contents", ""):
            try:
                (MAC_APP / d).rmdir()
            except OSError:
                pass
    else:
        _run("systemctl", "--user", "disable", "--now", "evolve-ai")
        UNIT.unlink(missing_ok=True)
        DESKTOP.unlink(missing_ok=True)
    print(f"Evolve no longer runs in the background. Your chats, lessons and settings are still in {BASE_DIR}.")


if __name__ == "__main__":
    actions = {"install": install, "uninstall": uninstall, "open": show, "restart": restart, "stop": stop,
               "status": lambda: print("Running in the background" if status().get("background") else "Running in a terminal" if status() else "Not running")}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        raise SystemExit(__doc__.strip())
    actions[sys.argv[1]]()
