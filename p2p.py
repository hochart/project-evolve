"""Peer-to-peer lesson sharing between Evolve nodes.

* Every node has its own Ed25519 key. The node ID is a fingerprint of that key.
* Lessons are signed by the node that proved them, so they can travel through other nodes unchanged.
* Sharing uses its own read-only port. The app itself (chat, files, running code) is never on that port.
* A lesson from another node is only used after its test passes here, inside a locked-down sandbox.
  If this computer has no working sandbox, the lesson is kept but not run and not used.
"""
import base64
import hashlib
import json
import os
import platform
import secrets
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from failure_memory import FailureMemory

BASE_DIR = Path(__file__).resolve().parent
KEY_FILE = BASE_DIR / "node_key.pem"
STATE_FILE = BASE_DIR / "p2p_state.json"
PEER_DB = BASE_DIR / "peer_memory.db"
P2P_PORT = int(os.environ.get("EVOLVE_P2P_PORT", "8766"))
DISCOVERY = ("239.77.86.69", int(os.environ.get("EVOLVE_DISCOVERY_PORT", "8767")))
SYNC_SECONDS = 300
MAX_LESSONS = 500
MAX_REPLY = 8 * 1024 * 1024
CLOCK_SKEW = 300
FIELDS = ("id", "error_signature", "root_cause", "general_rule", "pattern_hint", "tags", "task_id",
          "test_code", "passing_code", "created_at")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- keys and signatures ----------
def _crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError as e:
        raise ValueError("The cryptography package is missing. Run: pip install -r requirements.txt") from e
    return serialization, ed25519


_key_lock = threading.Lock()


def private_key():
    serialization, ed25519 = _crypto()
    with _key_lock:
        if not KEY_FILE.exists():
            pem = ed25519.Ed25519PrivateKey.generate().private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            fd = os.open(str(KEY_FILE), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(pem)
        return serialization.load_pem_private_key(KEY_FILE.read_bytes(), password=None)


def public_key() -> str:
    serialization, _ = _crypto()
    raw = private_key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def id_for_key(pub: str) -> str:
    return "evo-" + hashlib.sha256(base64.b64decode(pub, validate=True)).hexdigest()[:24]


def node_id() -> str:
    return id_for_key(public_key())


def sign(data: bytes) -> str:
    return base64.b64encode(private_key().sign(data)).decode("ascii")


def verify(pub: str, data: bytes, signature: str) -> bool:
    _, ed25519 = _crypto()
    from cryptography.exceptions import InvalidSignature
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(base64.b64decode(pub, validate=True)).verify(
            base64.b64decode(signature, validate=True), data)
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def _canonical(lesson: Dict) -> bytes:
    return b"evolve-lesson-v1\n" + json.dumps(lesson, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def open_envelope(env: Dict) -> Dict:
    """Return the lesson if the signature, ID and shape are right. Raises ValueError otherwise."""
    if not isinstance(env, dict) or not isinstance(env.get("lesson"), dict):
        raise ValueError("not a lesson")
    lesson, author = env["lesson"], env.get("author")
    if set(lesson) != set(FIELDS) or not isinstance(author, str):
        raise ValueError("unexpected fields")
    if not isinstance(lesson["tags"], list) or not all(isinstance(t, str) and len(t) <= 40 for t in lesson["tags"][:20]) or len(lesson["tags"]) > 20:
        raise ValueError("bad tags")
    for f in FIELDS:
        limit = 20000 if f in ("test_code", "passing_code") else 2000
        if f != "tags" and (not isinstance(lesson[f], str) or len(lesson[f]) > limit):
            raise ValueError(f"bad {f}")
    if not lesson["test_code"].strip() or not lesson["passing_code"].strip():
        raise ValueError("no test")
    if not verify(author, _canonical(lesson), str(env.get("signature"))):
        raise ValueError("signature doesn't match")
    if FailureMemory._make_id(lesson["error_signature"], lesson["general_rule"]) != lesson["id"]:
        raise ValueError("ID doesn't match")
    return lesson


# ---------- state ----------
_state_lock = threading.RLock()


def load_state() -> Dict:
    with _state_lock:
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {}
        state.setdefault("sharing", False)
        state.setdefault("peers", {})
        state.setdefault("private", [])
        return state


def change_state(fn):
    with _state_lock:
        state = load_state()
        result = fn(state)
        tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_FILE)
        return result


def _node_name() -> str:
    from node_setup import node_status
    return (node_status().get("name") or "Evolve node")[:60]


# ---------- sandbox ----------
_PROBE = """
import json, socket, sys
def blocked(fn):
    try: fn(); return False
    except Exception: return True
secret, target, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
open("inside.txt", "w").write("ok")
blocked(lambda: open(target, "w").write("x"))  # the parent checks whether this reached the real disk
import pytest
print(json.dumps({"read": blocked(lambda: open(secret).read()),
                  "net": blocked(lambda: socket.create_connection(("127.0.0.1", port), 2))}))
"""


def _python_dirs() -> List[str]:
    return sorted({os.path.realpath(p) for p in (sys.prefix, sys.base_prefix)} | {sys.prefix})


def _sandbox_command(work: str, args: List[str]) -> Optional[List[str]]:
    system = platform.system()
    if system == "Darwin" and os.path.exists("/usr/bin/sandbox-exec"):
        def paths(items):
            return " ".join(f"(subpath {json.dumps(p)})" for p in items)
        home = os.path.realpath(str(Path.home()))  # plus every other account's folder
        profile = (
            "(version 1)(allow default)(deny network*)(deny mach-lookup)"
            f"(deny file-write*)(allow file-write* {paths([work])} (literal \"/dev/null\"))"
            f"(deny file-read-data {paths([home, '/Users', os.path.realpath(str(BASE_DIR)), '/Volumes'])})"
            f"(allow file-read-data {paths([work, *_python_dirs()])})"
            f"(deny process-exec*)(allow process-exec* {paths(_python_dirs())})"
        )
        return ["/usr/bin/sandbox-exec", "-p", profile, *args]
    if system == "Linux" and shutil.which("bwrap"):
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        for p in ("/usr", "/bin", "/lib", "/lib64", "/sbin"):
            if os.path.islink(p):
                cmd += ["--symlink", os.readlink(p), p]
            elif os.path.isdir(p):
                cmd += ["--ro-bind", p, p]
        for p in _python_dirs():
            if not p.startswith("/usr"):
                cmd += ["--ro-bind", p, p]
        return [*cmd, "--bind", work, work, "--chdir", work, *args]
    return None


def _run_sandboxed(work: str, args: List[str], timeout: int = 20) -> Optional[subprocess.CompletedProcess]:
    cmd = _sandbox_command(work, [sys.executable, "-B", *args])
    if cmd is None:
        return None

    def limits():
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
        resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024,) * 2)

    env = {"PATH": "/usr/bin:/bin", "HOME": work, "TMPDIR": work, "USER": "sandbox", "LANG": "en_US.UTF-8", "PYTHONNOUSERSITE": "1"}
    return subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, errors="replace", timeout=timeout,
                          stdin=subprocess.DEVNULL, preexec_fn=limits)


_sandbox_ok: Optional[bool] = None
_sandbox_lock = threading.Lock()


def sandbox_ready() -> bool:
    """Prove the sandbox really blocks files and network before trusting it with anyone's code."""
    global _sandbox_ok
    with _sandbox_lock:
        if _sandbox_ok is None:
            _sandbox_ok = False
            secret = BASE_DIR / f".sandbox-check-{secrets.token_hex(4)}"
            target = secret.with_name(secret.name + "-write")
            try:
                secret.write_text("secret", encoding="utf-8")
                with socket.socket() as listener, tempfile.TemporaryDirectory() as tmp:
                    listener.bind(("127.0.0.1", 0))
                    listener.listen(1)
                    work = os.path.realpath(tmp)
                    (Path(work) / "probe.py").write_text(_PROBE, encoding="utf-8")
                    res = _run_sandboxed(work, ["probe.py", str(secret), str(target), str(listener.getsockname()[1])])
                    if res is not None and res.returncode == 0:
                        _sandbox_ok = json.loads(res.stdout) == {"read": True, "net": True} and not target.exists()
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            finally:
                for p in (secret, target):
                    p.unlink(missing_ok=True)
        return _sandbox_ok


def proof_passes(lesson: Dict) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.realpath(tmp)
        (Path(work) / "solution.py").write_text("from __future__ import annotations\n" + lesson["passing_code"], encoding="utf-8")
        (Path(work) / "test_solution.py").write_text(lesson["test_code"], encoding="utf-8")
        try:
            res = _run_sandboxed(work, ["-m", "pytest", "-q", "-p", "no:cacheprovider", "test_solution.py"], timeout=30)
        except subprocess.TimeoutExpired:
            return False
        return res is not None and res.returncode == 0


# ---------- lessons ----------
def _db():
    conn = sqlite3.connect(str(PEER_DB), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS p2p_lessons (
        id TEXT PRIMARY KEY, envelope TEXT NOT NULL, author TEXT NOT NULL, via TEXT NOT NULL,
        status TEXT NOT NULL, received_at TEXT NOT NULL)""")  # status: active | waiting | failed | removed
    return conn


def _local_rows(db_path: str) -> List[Dict]:
    path = BASE_DIR / db_path
    if not path.exists():
        return []
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM lessons ORDER BY created_at")]
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()


def my_envelopes(db_path: str) -> List[Dict]:
    """This node's own proven lessons, signed. Lessons marked private are left out."""
    hidden = set(load_state()["private"])
    author, out = public_key(), []
    for r in _local_rows(db_path):
        bundle = json.loads(r["proof_bundle"] or "{}") or {}
        if r["status"] != "active" or r["id"] in hidden or bundle.get("pytest_exit_code") != 0:
            continue
        lesson = {f: r.get(f) or "" for f in FIELDS}
        lesson.update(tags=json.loads(r["tags"] or "[]"), test_code=bundle.get("test_code") or "", passing_code=bundle.get("passing_code") or "")
        out.append({"lesson": lesson, "author": author, "signature": sign(_canonical(lesson))})
    return out


def shareable(db_path: str) -> List[Dict]:
    mine = my_envelopes(db_path)
    own = {r["id"] for r in _local_rows(db_path)}
    conn = _db()
    try:
        rows = conn.execute("SELECT id, envelope FROM p2p_lessons WHERE status = 'active' ORDER BY received_at DESC").fetchall()
    finally:
        conn.close()
    return (mine + [json.loads(r["envelope"]) for r in rows if r["id"] not in own])[:MAX_LESSONS]


def peer_lessons() -> List[Dict]:
    if not PEER_DB.exists():
        return []
    names = {i: p.get("name") for i, p in load_state()["peers"].items()}
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM p2p_lessons WHERE status IN ('active', 'waiting') ORDER BY received_at DESC").fetchall()
    finally:
        conn.close()
    out = []
    for r in rows:
        author = id_for_key(r["author"])
        out.append({**json.loads(r["envelope"])["lesson"], "status": r["status"], "author": author, "author_name": names.get(author) or author})
    return out


def remove_lesson(lesson_id: str) -> None:
    conn = _db()
    try:
        with conn:
            conn.execute("UPDATE p2p_lessons SET status = 'removed' WHERE id = ?", (lesson_id,))
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'lessons'").fetchone():
                conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
    finally:
        conn.close()


def _accept(env: Dict, lesson: Dict, via: str) -> str:
    status = "waiting"
    if sandbox_ready():
        status = "active" if proof_passes(lesson) else "failed"
    conn = _db()
    try:
        with conn:
            conn.execute("""INSERT INTO p2p_lessons VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET status = excluded.status WHERE p2p_lessons.status = 'waiting'""",
                         (lesson["id"], json.dumps(env), env["author"], via, status, now()))
    finally:
        conn.close()
    if status == "active":  # so the Evolve loop can use it too
        FailureMemory(db_path=str(PEER_DB)).add_lesson(
            **{k: lesson[k] for k in ("error_signature", "root_cause", "general_rule", "pattern_hint", "tags", "task_id", "test_code", "passing_code")},
            critic_source="peer")
    return status


# ---------- talking to other nodes ----------
class PeerError(Exception):
    pass


def normal_address(text: str) -> str:
    text = text.strip()
    url = urlparse(text if "://" in text else "http://" + text)
    if url.scheme not in ("http", "https") or not url.hostname:
        raise PeerError("Enter an address such as 192.168.1.20")
    host = f"[{url.hostname}]" if ":" in url.hostname else url.hostname
    try:
        port = url.port or (443 if url.scheme == "https" else P2P_PORT)
    except ValueError as e:
        raise PeerError("That port isn't valid") from e
    return f"{url.scheme}://{host}:{port}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))


def _get(address: str, path: str, target: str = "") -> Dict:
    import team
    headers, private, box, stamp = {}, "", "", str(int(time.time()))
    if target:
        private, box = team._new_box_key()  # used for this one reply only
        headers = {"X-Evolve-Key": public_key(), "X-Evolve-Time": stamp, "X-Evolve-Box": box,
                   "X-Evolve-Name": base64.b64encode(_node_name().encode("utf-8")).decode("ascii"), "X-Evolve-Port": str(P2P_PORT),
                   "X-Evolve-Sig": sign(f"evolve-request-v2\n{path}\n{target}\n{stamp}\n{box}".encode("utf-8"))}
    try:
        with _opener.open(urllib.request.Request(address + path, headers=headers), timeout=8) as resp:
            raw = resp.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise PeerError("That node sent too much data")
        data = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise PeerError(f"That's the address of the app, not the node. Node addresses usually end in :{P2P_PORT}") from e
        raise PeerError("Waiting for them to accept" if e.code == 403 else f"That node answered with an error ({e.code})") from e
    except (OSError, ValueError) as e:
        raise PeerError("Can't reach that node") from e
    if not isinstance(data, dict):
        raise PeerError("That isn't an Evolve node")
    if target:
        try:
            wrapped, key = data["sealed"], data["key"]
            if id_for_key(key) != target or not verify(key, f"evolve-reply-v2\n{path}\n{box}\n{wrapped['from']}\n{wrapped['box']}".encode("utf-8"), str(data["sig"])):
                raise ValueError
            data = team._unwrap(wrapped, private, box, f"{path}\n{stamp}")
        except (KeyError, TypeError, ValueError) as e:
            raise PeerError("That computer's reply couldn't be checked. Update Evolve on both computers") from e
    return data


def hello(address: str) -> Dict:
    """Ask a node who it is, and make it prove it holds the matching key."""
    nonce = secrets.token_hex(16)
    data = _get(address, f"/p2p/hello?nonce={nonce}")
    key = data.get("key")
    try:
        pid = id_for_key(key)
    except (ValueError, TypeError) as e:
        raise PeerError("That isn't an Evolve node") from e
    if not verify(key, f"evolve-hello-v1\n{nonce}\n{pid}".encode("utf-8"), str(data.get("signature"))):
        raise PeerError("That node couldn't prove its identity")
    return {"id": pid, "key": key, "name": str(data.get("name") or "")[:60] or pid}


def connect(address: str = "", peer_id: str = "") -> Dict:
    if not load_state()["sharing"]:
        raise PeerError("Turn on sharing first")
    if not address:
        address = load_state()["peers"].get(peer_id, {}).get("address") or _seen.get(peer_id, {}).get("address", "")
        if not address:
            raise PeerError("That node's address isn't known")
    address = normal_address(address)
    who = hello(address)
    if peer_id and who["id"] != peer_id:
        raise PeerError("A different node answered at that address")
    if who["id"] == node_id():
        raise PeerError("That's this node")

    def apply(state):
        peer = state["peers"].setdefault(who["id"], {"since": now()})
        peer.update(name=who["name"], key=who["key"], address=address, connected=True)
        peer.pop("asked", None)
    change_state(apply)
    return who


def disconnect(peer_id: str) -> None:
    change_state(lambda s: s["peers"].pop(peer_id, None))


_sync_lock = threading.Lock()


def sync_peer(peer_id: str, db_path: str) -> Dict:
    peer = load_state()["peers"][peer_id]
    result = {"new": 0, "waiting": 0, "rejected": 0, "error": ""}
    try:
        if hello(peer["address"])["id"] != peer_id:
            raise PeerError("A different node answered at that address")
        got = _get(peer["address"], "/p2p/lessons", peer_id)
        if "box" in got:  # computers in the same team encrypt this
            import team
            try:
                got = {"lessons": team.open_from_team(got["box"])}
            except ValueError as e:
                raise PeerError("Waiting for the team list to update") from e
        items = got.get("lessons")
        if not isinstance(items, list):
            raise PeerError("That node sent something unreadable")
        own = {r["id"] for r in _local_rows(db_path)}
        conn = _db()
        try:
            known = {r["id"]: r["status"] for r in conn.execute("SELECT id, status FROM p2p_lessons")}
        finally:
            conn.close()
        for env in items[:MAX_LESSONS]:
            try:
                lesson = open_envelope(env)
            except (ValueError, TypeError):
                result["rejected"] += 1
                continue
            if lesson["id"] in own or known.get(lesson["id"], "waiting") != "waiting" or (lesson["id"] in known and not sandbox_ready()):
                continue
            status = _accept(env, lesson, peer_id)
            result[{"active": "new", "waiting": "waiting"}.get(status, "rejected")] += 1
        others = _get(peer["address"], "/p2p/peers", peer_id).get("peers")
        for o in (others if isinstance(others, list) else [])[:50]:
            if isinstance(o, dict) and all(isinstance(o.get(k), str) for k in ("id", "name", "address")):
                try:
                    _remember(o["id"][:40], o["name"][:60], normal_address(o["address"]), peer["name"])
                except PeerError:
                    pass
    except PeerError as e:
        result["error"] = str(e)

    def apply(state):
        p = state["peers"].get(peer_id)
        if p:
            p["error"] = result["error"]
            if not result["error"]:
                p["last_sync"] = now()
                p["received"] = p.get("received", 0) + result["new"]
    change_state(apply)
    return result


def sync_all(db_path: str) -> Dict[str, Dict]:
    with _sync_lock:
        return {i: sync_peer(i, db_path) for i, p in load_state()["peers"].items() if p.get("connected")}


# ---------- discovery ----------
_seen: Dict[str, Dict] = {}


def _remember(pid: str, name: str, address: str, how: str) -> None:
    if pid != node_id() and (pid in _seen or len(_seen) < 200):
        _seen[pid] = {"id": pid, "name": name, "address": address, "how": how, "at": time.time()}


def _multicast_socket():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    s.bind(("", DISCOVERY[1]))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, struct.pack("4sl", socket.inet_aton(DISCOVERY[0]), socket.INADDR_ANY))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    s.settimeout(1)
    return s


def _discover(stop: threading.Event) -> None:
    try:
        s = _multicast_socket()
    except OSError as e:
        print(f"  [P2P] nearby discovery is off: {e}")
        return
    last = 0.0
    with s:
        while not stop.is_set():
            if time.time() - last > 15:
                last = time.time()
                try:
                    s.sendto(json.dumps({"evolve": 1, "id": node_id(), "name": _node_name(), "port": P2P_PORT}).encode("utf-8"), DISCOVERY)
                except OSError:
                    pass
            try:
                raw, (host, _) = s.recvfrom(2048)
                msg = json.loads(raw)
                if msg["evolve"] == 1:
                    if str(msg["id"])[:40] not in _seen:
                        last = 0.0  # someone new: say hello back at once
                    _remember(str(msg["id"])[:40], str(msg["name"])[:60], f"http://{host}:{int(msg['port'])}", "nearby")
            except (OSError, ValueError, KeyError, TypeError):
                pass


# ---------- the sharing port ----------
def _handler(db_path: str):
    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def _send(self, code: int, obj: Dict):
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_sealed(self, obj: Dict) -> None:
            """Encrypt a reply for the computer that asked, and sign it. Only used after its request was verified."""
            import team
            box = self.headers.get("X-Evolve-Box", "")
            wrapped = team._wrap(obj, box, f"{self.path}\n{self.headers.get('X-Evolve-Time')}")
            self._send(200, {"sealed": wrapped, "key": public_key(), "sig": sign(f"evolve-reply-v2\n{self.path}\n{box}\n{wrapped['from']}\n{wrapped['box']}".encode("utf-8"))})

        def _signer(self) -> Optional[str]:
            """ID of the node that signed this request, or None."""
            h = self.headers
            key, stamp = h.get("X-Evolve-Key", ""), h.get("X-Evolve-Time", "")
            try:
                pid = id_for_key(key)
                fresh = abs(time.time() - int(stamp)) < CLOCK_SKEW and len(base64.b64decode(h.get("X-Evolve-Box", ""), validate=True)) == 32
            except ValueError:
                return None
            if not fresh or not verify(key, f"evolve-request-v2\n{self.path}\n{node_id()}\n{stamp}\n{h.get('X-Evolve-Box', '')}".encode("utf-8"), h.get("X-Evolve-Sig", "")):
                return None
            return pid

        def _caller(self) -> Optional[str]:
            """ID of the connected node making this request, or None."""
            h, pid = self.headers, self._signer()
            if not pid:
                return None
            key, peers = h.get("X-Evolve-Key", ""), load_state()["peers"]
            if peers.get(pid, {}).get("connected"):
                return pid
            if pid not in peers and len(peers) < 200:  # show it to the user as a request
                try:
                    name = base64.b64decode(h.get("X-Evolve-Name", "")).decode("utf-8")[:60] or pid
                    host = f"[{self.client_address[0]}]" if ":" in self.client_address[0] else self.client_address[0]
                    address = f"http://{host}:{int(h.get('X-Evolve-Port', P2P_PORT))}"
                except ValueError:
                    return None
                change_state(lambda s: s["peers"].setdefault(pid, {"name": name, "key": key, "address": address, "connected": False, "asked": now()}))
            return None

        def do_POST(self):
            import team
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if self.path not in ("/p2p/team/join", "/p2p/team/wait") or not 0 < size <= 8192:
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                self._send(404, {"error": "not found"})
                return
            self._send(*(team.handle_join(data, self.client_address[0]) if self.path.endswith("join") else team.handle_wait(data)))

        def do_GET(self):
            import team
            url = urlparse(self.path)
            if url.path == "/p2p/team/state":
                caller = self._signer()
                code, out = team.state_for(caller) if caller else (403, {"error": "not connected"})
                self._send_sealed(out) if code == 200 else self._send(code, out)
            elif url.path == "/p2p/hello":
                nonce = parse_qs(url.query).get("nonce", [""])[0][:64]
                self._send(200, {"key": public_key(), "name": _node_name(), "signature": sign(f"evolve-hello-v1\n{nonce}\n{node_id()}".encode("utf-8"))})
            elif url.path in ("/p2p/lessons", "/p2p/peers"):
                caller = self._caller()
                if not caller:
                    self._send(403, {"error": "not connected"})
                elif url.path == "/p2p/lessons":
                    lessons = shareable(db_path)
                    self._send_sealed({"box": team.seal_for_team(lessons)} if team.is_member(caller) else {"lessons": lessons})
                else:
                    self._send_sealed({"peers": [{"id": i, "name": p["name"], "address": p["address"]}
                                               for i, p in load_state()["peers"].items() if p.get("connected") and i != caller]})
            else:
                self._send(404, {"error": "not found"})

        def log_message(self, *args):
            pass

    return Handler


_running: Optional[Tuple[ThreadingHTTPServer, threading.Event]] = None
_run_lock = threading.Lock()


def _sync_loop(db_path: str, stop: threading.Event) -> None:
    while not stop.wait(5):
        try:
            sync_all(db_path)
        except Exception as e:  # keep the loop alive; the next round tries again
            print(f"  [P2P] sync problem: {e}")
        if stop.wait(SYNC_SECONDS):
            return


def start(db_path: str) -> None:
    global _running
    with _run_lock:
        if _running:
            return
        import team
        public_key()
        try:
            server = ThreadingHTTPServer(("0.0.0.0", P2P_PORT), _handler(db_path))
        except OSError as e:
            raise PeerError(f"Port {P2P_PORT} is already in use on this computer") from e
        server.daemon_threads = True
        stop = threading.Event()
        for target, args in ((server.serve_forever, ()), (_discover, (stop,)), (_sync_loop, (db_path, stop)), (team.loop, (stop,))):
            threading.Thread(target=target, args=args, daemon=True).start()
        _running = (server, stop)


def stop() -> None:
    global _running
    with _run_lock:
        if _running:
            _running[1].set()
            _running[0].shutdown()
            _running[0].server_close()
            _running = None
            _seen.clear()


def set_sharing(on: bool, db_path: str) -> None:
    if on:
        start(db_path)
    else:
        stop()
    change_state(lambda s: s.update(sharing=on))


def set_private(lesson_id: str, private: bool) -> None:
    def apply(state):
        ids = set(state["private"])
        (ids.add if private else ids.discard)(lesson_id)
        state["private"] = sorted(ids)
    change_state(apply)


def _my_addresses() -> List[str]:
    try:  # picks the outgoing network address; nothing is sent
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return [f"{s.getsockname()[0]}:{P2P_PORT}"]
    except OSError:
        return []


def status(db_path: str) -> Dict:
    state = load_state()
    peers = [{"id": i, **{k: p.get(k) for k in ("name", "address", "connected", "last_sync", "received", "error", "team")}} for i, p in state["peers"].items()]
    fresh = [dict(v) for v in list(_seen.values()) if time.time() - v["at"] < (60 if v["how"] == "nearby" else 3600) and v["id"] not in state["peers"]]
    return {
        "sharing": bool(_running), "addresses": _my_addresses() if _running else [], "safe_testing": sandbox_ready() if _running else None,
        "shared_count": len(my_envelopes(db_path)) if KEY_FILE.exists() else 0,
        "peers": [p for p in peers if p["connected"]], "requests": [p for p in peers if not p["connected"]],
        "found": [{k: f[k] for k in ("id", "name", "address", "how")} for f in fresh],
    }
