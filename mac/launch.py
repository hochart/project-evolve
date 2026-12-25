"""What the Mac installer does when it is opened. Nothing is written before the person accepts.

  Contents/Resources/python   Python, with the few packages Evolve needs
  Contents/Resources/code     Evolve itself

Both are copied to ~/Library/Application Support/Evolve AI, where Evolve then runs from.
  --yes            accept without asking (used by the automatic test)
  --model NAME     use this model from the Evolve list
  --remove         remove Evolve, keep chats and settings
"""
import json
import os
import plistlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT = Path.home() / "Library/Application Support/Evolve AI"
APP, PYTHON = SUPPORT / "app", SUPPORT / "python"
PLIST = Path.home() / "Library/LaunchAgents/ai.evolve.node.plist"
LAUNCHER = Path.home() / "Applications/Evolve AI.app"
URL = "http://127.0.0.1:8765"
ICON = HERE / "evolve.icns"


def ask(text: str, *buttons: str) -> str:
    """Show a Mac dialog. The last button is the main one, the first one cancels."""
    script = """on run a
activate
set b to {}
repeat with i from 3 to count of a
set end of b to item i of a
end repeat
set d to display dialog (item 1 of a) with title "Evolve AI" buttons b default button (count of b) with icon (POSIX file (item 2 of a))
return button returned of d
end run"""
    p = subprocess.run(["/usr/bin/osascript", "-e", script, text, str(ICON), *buttons], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else buttons[0]


def installed_at() -> str:
    """The folder Evolve already runs from on this Mac, or an empty string."""
    try:
        return plistlib.loads(PLIST.read_bytes()).get("WorkingDirectory", "")
    except (OSError, ValueError, plistlib.InvalidFileException):
        return ""


def version(folder: Path) -> str:
    try:
        return (folder / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def answering() -> bool:
    try:
        with urllib.request.urlopen(URL + "/health", timeout=3) as r:
            return r.status == 200
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False


def open_evolve() -> None:
    subprocess.run(["/usr/bin/open", str(LAUNCHER) if LAUNCHER.exists() else URL], check=False)


def copy_files() -> None:
    """Python is swapped as a whole. Evolve's files are replaced one by one, so chats, lessons and settings stay."""
    SUPPORT.mkdir(parents=True, exist_ok=True)
    SUPPORT.chmod(0o700)
    fresh, old = SUPPORT / "python.new", SUPPORT / "python.old"
    for p in (fresh, old):
        shutil.rmtree(p, ignore_errors=True)
    # shutil.copy leaves out the "downloaded from the internet" mark, which the app itself has already been checked for
    shutil.copytree(HERE / "python", fresh, symlinks=True, copy_function=shutil.copy)
    if PYTHON.exists():
        os.replace(PYTHON, old)
    os.replace(fresh, PYTHON)
    shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(HERE / "code", APP, copy_function=shutil.copy, dirs_exist_ok=True)


def service(action: str) -> None:
    p = subprocess.run([str(PYTHON / "bin/python3.13"), str(APP / "evolve_service.py"), action], cwd=APP, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-400:])


def begin_setup(model: str) -> None:
    """The person has accepted, so let Evolve fetch its model right away. Its window shows the progress."""
    def call(path, body=None):
        req = urllib.request.Request(URL + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    try:
        if not call("/api/node").get("active"):
            call("/api/setup/start", {"model": model})
    except (OSError, ValueError):
        pass  # the window then shows its own "Accept and start" with the reason


def install(model: str) -> None:
    copy_files()
    service("install")  # also opens the Evolve window
    begin_setup(model)


def remove(everything: bool) -> None:
    service("uninstall")
    if everything:
        shutil.rmtree(SUPPORT)
    else:
        shutil.rmtree(PYTHON, ignore_errors=True)


def main() -> None:
    args = sys.argv[1:]
    yes, model = "--yes" in args, args[args.index("--model") + 1] if "--model" in args else ""
    where = installed_at()
    if "--remove" in args:
        if where and Path(where) == APP:
            remove(False)
        return
    if where and Path(where) != APP:
        # someone's own copy, for example a developer's folder: never replace it
        if yes or ask(f"Evolve is already on this Mac.\n\nIt runs from {where}, so nothing was changed.", "Close", "Open Evolve") == "Open Evolve":
            open_evolve()
        return
    if not where and answering():
        ask("Evolve is already running on this Mac, from another window.\n\nClose it there first, then open this again.", "OK")
        return
    if where and PYTHON.exists():
        if version(APP) == version(HERE / "code") and not yes:
            choice = ask("Evolve is already on this Mac and up to date.", "Close", "Remove Evolve", "Open Evolve")
            if choice == "Open Evolve":
                open_evolve()
            elif choice == "Remove Evolve":
                sure = ask("Remove Evolve from this Mac?\n\nDelete everything also deletes your chats, lessons, documents and settings, and can’t be undone. "
                           "AI models stay, because other apps may use them.", "Cancel", "Delete everything", "Keep my chats")
                if sure != "Cancel":
                    remove(sure == "Delete everything")
                    ask("Evolve is removed." + ("" if sure == "Delete everything" else " Your chats and settings are kept for next time."), "OK")
            return
        if not yes and ask("Update Evolve?\n\nYour chats, lessons and settings stay as they are.", "Cancel", "Update") != "Update":
            return
    elif not yes and ask(
            "Use Evolve on this computer?\n\n"
            "Evolve adds its files to your home folder, starts when you log in, and downloads a free AI model, up to 5 GB. "
            "Your chats and files stay on this computer unless you choose otherwise.\n\n"
            "To remove it later, open this installer again.", "Cancel", "Accept and start") != "Accept and start":
        return
    install(model)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(repr(e), file=sys.stderr)
        if "--yes" not in sys.argv and "--remove" not in sys.argv:
            ask(f"Evolve could not finish.\n\n{str(e)[:300]}\n\nPlease open the installer again.", "OK")
        sys.exit(1)
