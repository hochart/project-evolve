"""The approved model list: which models Evolve offers, and which exact versions have been tested.

models.json ships with the code. A newer list can also be fetched once a day, but only if it is signed by the
key in publisher_key.txt. Without that file, nothing is fetched. publish_models.py makes and signs the list.
"""
import base64
import json
import os
import platform
import re
import threading
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
BUNDLED = BASE_DIR / "models.json"
CACHED = BASE_DIR / "models_cache.json"
PUBLISHER_KEY = BASE_DIR / "publisher_key.txt"
LIST_URL = os.environ.get("EVOLVE_MODELS_URL", "https://raw.githubusercontent.com/hochart/project-evolve/main/models.json")
CHECK_SECONDS = 24 * 3600
_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,60}(:[A-Za-z0-9][A-Za-z0-9._-]{0,60})?")
_DIGEST = re.compile(r"[0-9a-f]{64}")


def platform_name() -> str:
    """Ollama can give different files for one model name on different systems, so versions are kept per system."""
    return f"{platform.system()}-{platform.machine()}".lower()


def signed_bytes(listing: Dict) -> bytes:
    return b"evolve-models-v1\n" + json.dumps(listing, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def check_shape(listing: Dict) -> Dict:
    if not isinstance(listing, dict) or not isinstance(listing.get("version"), int) or not isinstance(listing.get("models"), list):
        raise ValueError("not a model list")
    seen = set()
    for m in listing["models"]:
        ok = (isinstance(m, dict) and isinstance(m.get("id"), str) and _ID.fullmatch(m["id"]) and m["id"] not in seen
              and all(isinstance(m.get(k), str) and len(m[k]) <= 80 for k in ("name", "family", "about"))
              and isinstance(m.get("size_gb"), (int, float)) and 0 <= m["size_gb"] < 5000)
        if not ok:
            raise ValueError("bad model entry")
        seen.add(m["id"])
        for v in m.get("versions", {}).values():
            if not _DIGEST.fullmatch(v["approved"]) or not all(_DIGEST.fullmatch(d) for d in v.get("previous", [])):
                raise ValueError("bad version entry")
    return listing


def read_signed(path_or_text) -> Dict:
    """Return the list only if the publisher's signature is right."""
    from p2p import verify
    text = path_or_text.read_text(encoding="utf-8") if isinstance(path_or_text, Path) else path_or_text
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("list"), dict):
        raise ValueError("not a model list")
    key = PUBLISHER_KEY.read_text(encoding="ascii").strip()
    if not verify(key, signed_bytes(data["list"]), str(data.get("signature"))):
        raise ValueError("the signature doesn't match")
    return check_shape(data["list"])


_lock = threading.Lock()
_loaded: Optional[Dict] = None


def current() -> Dict:
    """The newest list we can trust. The bundled one is trusted because it arrived with the code."""
    global _loaded
    with _lock:
        if _loaded is None:
            best = check_shape(json.loads(BUNDLED.read_text(encoding="utf-8"))["list"])
            if CACHED.exists() and PUBLISHER_KEY.exists():
                try:
                    cached = read_signed(CACHED)
                    if cached["version"] > best["version"]:
                        best = cached
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                    print(f"  [MODELS] ignored the saved list: {e}")
            _loaded = best
        return _loaded


def models() -> List[Dict]:
    return current()["models"]


def refresh() -> bool:
    """Fetch the published list. Returns True if a newer one was accepted."""
    global _loaded
    if not PUBLISHER_KEY.exists():
        return False
    with urllib.request.urlopen(LIST_URL, timeout=15) as resp:
        raw = resp.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("the list is too large")
    text = raw.decode("utf-8")
    listing = read_signed(text)
    if listing["version"] <= current()["version"]:  # never step back to an older list
        return False
    tmp = CACHED.with_name(CACHED.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, CACHED)
    with _lock:
        _loaded = None
    return True


def start_daily_check() -> None:
    def loop():
        while True:
            try:
                if refresh():
                    print(f"  [MODELS] new approved list, version {current()['version']}")
            except Exception as e:  # offline or a bad list: keep the current one and try again tomorrow
                print(f"  [MODELS] couldn't check for a new list: {e}")
            time.sleep(CHECK_SECONDS)

    if PUBLISHER_KEY.exists():
        threading.Thread(target=loop, daemon=True).start()


def version_state(model: Dict, digest: str) -> str:
    """approved, update (an older approved version is installed), unknown (not reviewed) or '' (nothing to compare)."""
    v = model.get("versions", {}).get(platform_name())
    if not v or not digest:
        return ""
    if digest == v["approved"]:
        return "approved"
    return "update" if digest in v.get("previous", []) else "unknown"
