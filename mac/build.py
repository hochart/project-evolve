"""Build the Mac installer: python3 mac/build.py [output folder]

Runs on a Mac with Apple's command line tools (GitHub does it, see .github/workflows/mac-app.yml).
On other systems it only assembles the files, to check them.
"""
import hashlib
import plistlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "Install Evolve AI"
PYTHON_URL = ("https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
              "cpython-3.13.18%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz")
PYTHON_SHA256 = "d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8"
# Named one by one, so a chat, a key or a database in this folder can never end up in the installer.
FILES = ["app.html", "catalog.json", "models.json", "templates.json", "publisher_key.txt", "requirements.txt", "LICENSE"]
CODE = ["about_me", "brain", "calc", "chats_store", "computer_info", "docs", "docs_extract", "easy_setup", "efficiency", "evolve_cli", "evolve_mcp",
        "evolve_service", "failure_memory", "intra", "language", "memory_gate", "model_list", "model_updates", "node_server", "node_setup", "p2p",
        "recall_memory", "repo_runner", "router", "runner", "site_builder", "site_design", "sync", "tasks", "team", "template_edit", "verifier"]
SCRIPTS = ["node_shell.js", "profile_ui.js", "recall_ui.js", "recents_ui.js", "templates_ui.js", "voice_ui.js"]
FOLDERS = ["icons", "templates", "vendor"]
HOME = ["index.html", "site.css", "site.js", "cmd.js", "why.js", "tour.js", "icon.png", "schibsted.woff2"]  # the home page inside the app


def fetch_python(cache: Path) -> Path:
    archive = cache / "python.tar.gz"
    if not archive.exists():
        cache.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(PYTHON_URL, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != PYTHON_SHA256:
        archive.unlink()
        raise SystemExit("The Python download doesn't match its fingerprint.")
    return archive


def build(out: Path) -> Path:
    mac = sys.platform == "darwin"
    app = out / f"{NAME}.app"
    shutil.rmtree(app, ignore_errors=True)
    res = app / "Contents/Resources"
    (app / "Contents/MacOS").mkdir(parents=True)
    with tarfile.open(fetch_python(out / "cache")) as t:
        t.extractall(res, filter="data")  # makes Resources/python
    site = res / "python/lib/python3.13/site-packages"
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-compile", "--only-binary=:all:", "--platform", "macosx_11_0_arm64",
                    "--python-version", "3.13", "--implementation", "cp", "--target", str(site), "-r", str(ROOT / "requirements.txt")], check=True)
    for extra in ("lib/python3.13/test", "lib/python3.13/idlelib", "lib/python3.13/turtledemo", "lib/python3.13/ensurepip", "share", "include"):
        shutil.rmtree(res / "python" / extra, ignore_errors=True)

    code = res / "code"
    code.mkdir()
    for f in [*FILES, *(c + ".py" for c in CODE), *SCRIPTS]:
        shutil.copyfile(ROOT / f, code / f)
    for d in FOLDERS:
        shutil.copytree(ROOT / d, code / d, ignore=shutil.ignore_patterns(".*", "__pycache__"))
    (code / "site").mkdir()
    for f in HOME:
        shutil.copyfile(ROOT / "site" / f, code / "site" / f)
    digest = hashlib.sha256()
    for p in sorted(code.rglob("*")):
        if p.is_file():
            digest.update(p.relative_to(code).as_posix().encode() + b"\0" + p.read_bytes())
    now = datetime.now(timezone.utc)
    (code / "VERSION").write_text(f"{now:%Y.%m.%d}-{digest.hexdigest()[:10]}\n", encoding="utf-8")

    shutil.copyfile(ROOT / "mac/launch.py", res / "launch.py")
    shutil.copyfile(ROOT / "icons/evolve.icns", res / "evolve.icns")
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleIdentifier": "ai.evolve.installer", "CFBundleExecutable": "install",
        "CFBundleIconFile": "evolve", "CFBundlePackageType": "APPL", "CFBundleVersion": f"{now:%Y%m%d%H%M}",
        "CFBundleShortVersionString": f"{now:%Y.%m.%d}", "LSMinimumSystemVersion": "14.0", "LSUIElement": True,
    }))
    if not mac:
        print("Assembled without the launcher and signature. Build on a Mac to get a working installer.")
        return app
    subprocess.run(["clang", "-arch", "arm64", "-mmacosx-version-min=14.0", "-O2", "-Wall", "-o", str(app / "Contents/MacOS/install"), str(ROOT / "mac/launcher.c")], check=True)
    # Every program inside is signed first, then the app around them. "-" is a local signature; Apple's needs a developer account.
    for p in sorted(res.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.open("rb").read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
            subprocess.run(["codesign", "--force", "--sign", "-", str(p)], check=True, capture_output=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(out / "Install-Evolve-AI.zip")], check=True)
    return app


if __name__ == "__main__":
    print(build(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist").resolve()))
