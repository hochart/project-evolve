"""Office teams: join with a code, share approved answers. Works directly between computers, with no server.

* The person who creates the team is its admin. The list of computers is signed by the admin's key, so nobody else can change it.
* A team code has 80 random bits, works once and lasts 15 minutes. It only lets a computer ask: the admin compares a number shown
  on both screens and approves. The number is fixed by both sides, so someone in between can't make the two screens agree.
* Everything the team exchanges is encrypted with a team key. Removing a computer replaces that key for everyone who stays.
* Members suggest answers; only answers signed by the admin are used. Documents, chats and personal memory are never sent.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

import p2p

FILE = Path(__file__).resolve().parent / "team.json"
LOG = FILE.with_name("team_log.jsonl")
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0, 1, I or O
INVITE_MINUTES = 15
MAX_MEMBERS, MAX_ANSWERS, MAX_PROPOSALS = 50, 500, 200
Q_LEN, A_LEN = 300, 4000
_lock = threading.RLock()
_online: Dict[str, float] = {}
_joining: Optional[Dict] = None  # our own request, while the admin decides


# ---------- small cryptographic helpers ----------
def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _seal(key: bytes, obj, about: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = secrets.token_bytes(12)
    return _b64(nonce + AESGCM(key).encrypt(nonce, json.dumps(obj, ensure_ascii=False).encode("utf-8"), about.encode("utf-8")))


def _unseal(key: bytes, box: str, about: str):
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        raw = base64.b64decode(box, validate=True)
        return json.loads(AESGCM(key).decrypt(raw[:12], raw[12:], about.encode("utf-8")))
    except (InvalidTag, ValueError, TypeError) as e:
        raise ValueError("can't open this") from e


def _new_box_key():
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    k = X25519PrivateKey.generate()
    return _b64(k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())), _b64(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw))


def _shared(private: bytes, public: bytes, both: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    secret = X25519PrivateKey.from_private_bytes(private).exchange(X25519PublicKey.from_public_bytes(public))
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=both, info=b"evolve-team-key-v1").derive(secret)


def _wrap(secret: str, box: str, about: str) -> Dict:
    """Encrypt the team key so that only the owner of `box` can read it."""
    private, public = _new_box_key()
    k = _shared(base64.b64decode(private), base64.b64decode(box), base64.b64decode(public) + base64.b64decode(box))
    return {"from": public, "box": _seal(k, secret, about)}


def _unwrap(w: Dict, private: str, box: str, about: str) -> str:
    k = _shared(base64.b64decode(private), base64.b64decode(w["from"]), base64.b64decode(w["from"]) + base64.b64decode(box))
    return _unseal(k, w["box"], about)


def _bytes(kind: str, body: Dict) -> bytes:
    return f"evolve-team-{kind}-v1\n".encode() + json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sign(kind: str, body: Dict) -> Dict:
    return {"body": body, "key": p2p.public_key(), "sig": p2p.sign(_bytes(kind, body))}


def _signed_by(kind: str, doc, key: str) -> Optional[Dict]:
    if isinstance(doc, dict) and isinstance(doc.get("body"), dict) and doc.get("key") == key and p2p.verify(key, _bytes(kind, doc["body"]), str(doc.get("sig"))):
        return doc["body"]
    return None


def _code_key(code: str) -> bytes:
    return hashlib.scrypt(code.encode("ascii"), salt=b"evolve-team-invite-v1", n=2 ** 14, r=8, p=1, dklen=32)


def _clean_code(code: str) -> str:
    code = re.sub(r"[^A-Z0-9]", "", code.upper())
    if len(code) != 16 or any(c not in ALPHABET for c in code):
        raise ValueError("A team code has 16 letters and numbers, like K7PM-4QXD-9TRW-2HNB. Check it and try again.")
    return code


def _text(value, limit: int, what: str) -> str:
    value = str(value or "").replace("\x00", "").strip()
    if not value:
        raise ValueError(f"Add {what}.")
    if len(value) > limit:
        raise ValueError(f"Keep {what} under {limit} characters.")
    return value


# ---------- what is saved ----------
def _load() -> Dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(t: Dict) -> None:
    tmp = FILE.with_name(FILE.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def _team() -> Dict:
    t = _load()
    if not t.get("id"):
        raise ValueError("This computer isn't in a team.")
    return t


def _admin() -> Dict:
    t = _team()
    if t["admin"] != p2p.public_key():
        raise ValueError("Only the person who created the team can do that.")
    return t


def _members(t: Dict) -> List[Dict]:
    return t["roster"]["body"]["members"]


def _about(t_id: str, epoch: int) -> str:
    return f"{t_id}/{epoch}"


def _publish(t: Dict, members: List[Dict], new_key: bool = False) -> None:
    """Admin only: sign a new list of computers, with the team key wrapped for each of them."""
    old = t["roster"]["body"] if t.get("roster") else {"version": 0, "epoch": 0}
    if new_key or not t.get("secret"):
        t["secret"], epoch = _b64(secrets.token_bytes(32)), old["epoch"] + 1
    else:
        epoch = old["epoch"]
    body = {"team": t["id"], "name": t["name"], "version": old["version"] + 1, "epoch": epoch,
            "members": [{**{k: m[k] for k in ("id", "key", "box", "name")}, "wrapped": _wrap(t["secret"], m["box"], _about(t["id"], epoch) + "/" + m["id"])} for m in members]}
    t["roster"] = _sign("roster", body)


def _link_peers(t: Dict) -> None:
    """Computers in the team also share proven lessons, so connect them without asking again."""
    me = p2p.node_id()
    names = {m["id"]: m for m in _members(t)} if t.get("id") else {}

    def apply(state):
        for i in [i for i, p in state["peers"].items() if p.get("team") and i not in names]:
            del state["peers"][i]
        for i, m in names.items():
            if i == me:
                continue
            p = state["peers"].setdefault(i, {"since": p2p.now(), "address": t["addresses"].get(i, "")})
            p.update(name=m["name"], key=m["key"], connected=True, team=True)
            p["address"] = t["addresses"].get(i) or p.get("address", "")
            p.pop("asked", None)
    p2p.change_state(apply)


# ---------- history ----------
def log(kind: str, what: str, who: str = "") -> None:
    """One line per event, kept on this computer. Each line carries a fingerprint of the one before, so a changed or missing line shows."""
    with _lock:
        last = ""
        try:
            with open(LOG, "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 8192))
                last = json.loads(f.read().splitlines()[-1])["hash"]
        except (OSError, ValueError, IndexError, KeyError):
            pass
        row = {"at": p2p.now(), "kind": kind, "what": what[:500], "who": who[:60], "before": last}
        row["hash"] = _row_hash(row)
        fd = os.open(str(LOG), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _row_hash(row: Dict) -> str:
    return hashlib.sha256(json.dumps({k: row[k] for k in ("at", "kind", "what", "who", "before")}, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def history() -> Dict:
    try:
        lines = LOG.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {"rows": [], "whole": True}
    rows, before, whole = [], "", True
    for line in lines:
        try:
            r = json.loads(line)
            if r["before"] != before or r["hash"] != _row_hash(r):
                whole = False
            before = r["hash"]
            rows.append({k: str(r[k]) for k in ("at", "kind", "what", "who")})
        except (ValueError, KeyError, TypeError):
            whole = False
    return {"rows": rows[::-1], "whole": whole}


def history_csv() -> bytes:
    import csv
    import io
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Time (UTC)", "What happened", "By"])
    safe = lambda v: "'" + v if v[:1] in "=+-@\t\r" else v  # a name must not run as a spreadsheet formula
    for r in history()["rows"][::-1]:
        w.writerow([r["at"], safe(r["what"]), safe(r["who"])])
    return out.getvalue().encode("utf-8-sig")


# ---------- creating and joining ----------
def create(name: str, db_path: str) -> None:
    with _lock:
        if _load().get("id"):
            raise ValueError("This computer is already in a team. Leave it first.")
        name = _text(name, 60, "a team name")
        p2p.set_sharing(True, db_path)
        private, box = _new_box_key()
        t = {"id": secrets.token_hex(16), "name": name, "admin": p2p.public_key(), "box_private": private, "box": box, "addresses": {}, "answers": {}, "proposals": {}, "denied": []}
        _publish(t, [{"id": p2p.node_id(), "key": p2p.public_key(), "box": box, "name": p2p._node_name()}])
        _new_invite(t)
        _save(t)
        log("created", f"Created the team {name}", p2p._node_name())


def _new_invite(t: Dict) -> None:
    code = "".join(secrets.choice(ALPHABET) for _ in range(16))
    t["invite"] = {"code": code, "key": _b64(_code_key(code)), "until": time.time() + INVITE_MINUTES * 60}


def new_invite() -> None:
    with _lock:
        t = _admin()
        _new_invite(t)
        _save(t)
        log("code", "Made a new team code", p2p._node_name())


def stop_invite() -> None:
    with _lock:
        t = _admin()
        t.pop("invite", None)
        _save(t)


def join(code: str, address: str, db_path: str) -> None:
    """Use a code once. The admin then compares a number on both screens and approves."""
    global _joining
    code = _clean_code(code)
    if _load().get("id"):
        raise ValueError("This computer is already in a team. Leave it first.")
    p2p.set_sharing(True, db_path)
    key = _code_key(code)
    tried, end, old = {}, time.time() + (12 if address else 25), ""
    while time.time() < end:
        near = [p2p.normal_address(address)] if address else [s["address"] for s in list(p2p._seen.values())] + [p["address"] for p in p2p.load_state()["peers"].values() if p.get("address")]
        for a in dict.fromkeys(near):
            if time.time() - tried.get(a, 0) < 5:
                continue
            tried[a] = time.time()
            try:
                _joining = _ask_to_join(a, key)
                threading.Thread(target=_wait_for_yes, args=(_joining, db_path), daemon=True).start()
                return
            except p2p.PeerError as e:
                old = str(e)
        time.sleep(0.5)
    if address and old:
        raise ValueError(f"{old}. Check the address, and that Evolve is running there.")
    raise ValueError("No computer with that code was found. A code works once, for 15 minutes. Check that both computers are on the same Wi-Fi, then ask for a new code.")


def cancel_join() -> None:
    global _joining
    _joining = None


def _post(address: str, path: str, obj: Dict) -> Dict:
    req = urllib.request.Request(address + path, data=json.dumps(obj).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with p2p._opener.open(req, timeout=6) as r:
            return json.loads(r.read(p2p.MAX_REPLY))
    except urllib.error.HTTPError as e:
        if e.code == 409:
            raise p2p.PeerError("This team is full") from e
        raise p2p.PeerError("That computer doesn't know this code") from e
    except (OSError, ValueError) as e:
        raise p2p.PeerError("Can't reach that computer") from e


def _number(admin: str, team: str, key: str, box: str, mine: str, theirs: str) -> str:
    """Six digits for people to compare. Neither side can steer them, because the joiner commits to its part before seeing the other."""
    n = int.from_bytes(hashlib.sha256("\n".join(["evolve-team-number-v1", admin, team, key, box, mine, theirs]).encode()).digest()[:8], "big") % 10 ** 6
    return f"{n // 1000:03d} {n % 1000:03d}"


def _ask_to_join(address: str, key: bytes) -> Dict:
    private, box = _new_box_key()
    mine = secrets.token_hex(32)
    commit = hashlib.sha256(mine.encode()).hexdigest()
    body = {"id": p2p.node_id(), "box": box, "name": p2p._node_name(), "port": p2p.P2P_PORT, "time": int(time.time()), "commit": commit}
    reply = _post(address, "/p2p/team/join", {"box": _seal(key, _sign("join", body), "join")})
    try:
        got = _unseal(key, reply["box"], "hold/" + commit)
        j = {"address": address, "key": key, "private": private, "box": box, "mine": mine, "commit": commit, "state": "waiting", "until": time.time() + INVITE_MINUTES * 60,
             "id": got["id"], "team": str(got["name"])[:60], "admin": got["admin"], "by": str(got["by"])[:60], "number": _number(got["admin"], got["id"], p2p.public_key(), box, mine, got["part"])}
        _poll(j)  # reveals our part, so the number appears on the admin's screen too
    except (ValueError, KeyError, TypeError) as e:
        raise p2p.PeerError("That computer answered in a way Evolve can't trust") from e
    return j


def _poll(j: Dict) -> Dict:
    body = {"id": p2p.node_id(), "part": j["mine"], "time": int(time.time())}
    reply = _post(j["address"], "/p2p/team/wait", {"id": p2p.node_id(), "box": _seal(j["key"], _sign("wait", body), "wait")})
    return _unseal(j["key"], reply["box"], "answer/" + j["commit"])


def _wait_for_yes(j: Dict, db_path: str) -> None:
    while _joining is j and time.time() < j["until"]:
        time.sleep(2)
        try:
            got = _poll(j)
            if got["state"] == "declined":
                j["state"] = "declined"
                return
            if got["state"] != "approved":
                continue
            t = {"id": j["id"], "name": j["team"], "admin": j["admin"], "box_private": j["private"], "box": j["box"], "addresses": {p2p.id_for_key(j["admin"]): j["address"]}, "answers": {}, "proposals": {}, "denied": []}
            if _joining is not j or not _take_roster(t, got["roster"]):
                raise ValueError("bad list")
        except p2p.PeerError:
            continue
        except (ValueError, KeyError, TypeError, LookupError):
            j["state"] = "failed"
            return
        with _lock:
            _save(t)
            _link_peers(t)
        log("joined", f"Joined {t['name']}", j["by"])
        _online[p2p.id_for_key(j["admin"])] = time.time()
        cancel_join()
        p2p_sync(db_path)
        return
    if _joining is j:
        j["state"] = "late"


def _pending(t: Dict) -> Dict:
    """Computers that used a code and wait for the admin. They are forgotten after 15 minutes."""
    t["pending"] = {i: w for i, w in t.get("pending", {}).items() if w["until"] > time.time()}
    return t["pending"]


def _opened(key: bytes, data: Dict, kind: str) -> tuple:
    doc = _unseal(key, str(data.get("box")), kind)
    body = _signed_by(kind, doc, str(doc.get("key")))
    if not body or body["id"] != p2p.id_for_key(doc["key"]) or abs(time.time() - int(body["time"])) > p2p.CLOCK_SKEW:
        raise ValueError
    return doc["key"], body


def handle_join(data: Dict, host: str) -> tuple:
    """Runs on the admin's computer when someone uses the code. The code stops working at once; nobody is let in yet."""
    with _lock:
        t = _load()
        invite = t.get("invite")
        if not invite or invite["until"] < time.time() or t.get("admin") != p2p.public_key():
            return 403, {"error": "no invitation"}
        key = base64.b64decode(invite["key"])
        try:
            public, body = _opened(key, data, "join")
            if len(base64.b64decode(body["box"], validate=True)) != 32 or not re.fullmatch(r"[0-9a-f]{64}", body["commit"]) or body["id"] == p2p.node_id():
                raise ValueError
            name, port = str(body["name"])[:60] or body["id"], int(body["port"])
        except (ValueError, KeyError, TypeError, AttributeError):
            return 403, {"error": "wrong code"}
        if len([m for m in _members(t) if m["id"] != body["id"]]) >= MAX_MEMBERS:
            return 409, {"error": "full"}
        part = secrets.token_hex(32)
        _pending(t)[body["id"]] = {"key": public, "box": body["box"], "name": name, "commit": body["commit"], "part": part, "code": invite["key"], "number": "", "state": "waiting",
                                   "address": f"http://{'[' + host + ']' if ':' in host else host}:{port}", "until": time.time() + INVITE_MINUTES * 60}
        t.pop("invite", None)
        _save(t)
        log("asked", f"{name} used the team code and asked to join", name)
        return 200, {"box": _seal(key, {"id": t["id"], "name": t["name"], "admin": t["admin"], "by": p2p._node_name(), "part": part}, "hold/" + body["commit"])}


def handle_wait(data: Dict) -> tuple:
    with _lock:
        t = _load()
        w = _pending(t).get(str(data.get("id"))) if t.get("id") else None
        if not w:
            return 403, {"error": "no request"}
        key = base64.b64decode(w["code"])
        try:
            public, body = _opened(key, data, "wait")
            if public != w["key"] or hashlib.sha256(str(body["part"]).encode()).hexdigest() != w["commit"]:
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            return 403, {"error": "not the same computer"}
        if not w["number"]:
            w["number"] = _number(t["admin"], t["id"], w["key"], w["box"], str(body["part"]), w["part"])
            _save(t)
        out = {"state": w["state"], **({"roster": t["roster"]} if w["state"] == "approved" else {})}
        return 200, {"box": _seal(key, out, "answer/" + w["commit"])}


def admit(member: str, yes: bool, number: str) -> None:
    """The admin's decision. The number that was on the screen comes back, so a different request can't slip in."""
    with _lock:
        t = _admin()
        w = _pending(t).get(member)
        if not w or w["state"] != "waiting" or not w["number"] or w["number"] != number:
            raise ValueError("That request is no longer there. Make a new code and try again.")
        w["state"] = "approved" if yes else "declined"
        if yes:
            t["addresses"][member] = w["address"]
            _publish(t, [m for m in _members(t) if m["id"] != member] + [{"id": member, "key": w["key"], "box": w["box"], "name": w["name"]}])
        _save(t)
        if yes:
            _link_peers(t)
            _online[member] = time.time()
        log("approved" if yes else "declined", f"{w['name']} was {'let in' if yes else 'refused'}, computer {member}", p2p._node_name())


def leave() -> None:
    with _lock:
        t = _team()
        if t["admin"] == p2p.public_key() and len(_members(t)) > 1:
            raise ValueError("You created this team. Remove the other computers first, then leave.")
        _forget(t)


def _forget(t: Dict, removed: bool = False) -> None:
    log("left", f"{'Was removed from' if removed else 'Left'} {t['name']}. Its answers were deleted here", "" if removed else p2p._node_name())
    _link_peers({})
    _save({"removed_from": t["name"]} if removed else {})
    _online.clear()


def remove_member(member: str) -> None:
    with _lock:
        t = _admin()
        if member == p2p.node_id():
            raise ValueError("That's this computer. Use Leave team instead.")
        name = next((m["name"] for m in _members(t) if m["id"] == member), member)
        _pending(t).pop(member, None)
        _publish(t, [m for m in _members(t) if m["id"] != member], new_key=True)
        t["addresses"].pop(member, None)
        t["proposals"] = {i: d for i, d in t["proposals"].items() if d["body"]["author"] != member}
        t.pop("invite", None)  # they know the old code
        _save(t)
        _link_peers(t)
        log("removed", f"{name} was removed, computer {member}. The team got a new encryption key", p2p._node_name())


# ---------- keeping computers in step ----------
def _take_roster(t: Dict, doc) -> bool:
    """Accept a newer list if the admin signed it. False if it isn't valid; raises LookupError if we were removed."""
    body = _signed_by("roster", doc, t["admin"])
    if not body or body.get("team") != t["id"]:
        return False
    if t.get("roster") and body["version"] <= t["roster"]["body"]["version"]:
        return True
    me = next((m for m in body["members"] if m["id"] == p2p.node_id()), None)
    if not me:
        raise LookupError
    t["secret"] = _unwrap(me["wrapped"], t["box_private"], t["box"], _about(t["id"], body["epoch"]) + "/" + me["id"])
    t["roster"], t["name"] = doc, str(body["name"])[:60]
    return True


def is_member(pid: str) -> bool:
    t = _load()
    return bool(t.get("id")) and any(m["id"] == pid for m in _members(t))


def seal_for_team(obj) -> str:
    t = _load()
    return _seal(base64.b64decode(t["secret"]), obj, _about(t["id"], t["roster"]["body"]["epoch"]))


def open_from_team(box: str):
    t = _load()
    if not t.get("id"):
        raise ValueError("no team")
    return _unseal(base64.b64decode(t["secret"]), box, _about(t["id"], t["roster"]["body"]["epoch"]))


def state_for(caller: str) -> tuple:
    """What this computer tells another one that asks."""
    with _lock:
        t = _load()
        if not t.get("id"):
            return 403, {"error": "no team"}
        if not is_member(caller):
            return 200, {"roster": t["roster"]}  # signed proof that they are no longer in it; they can't open anything else
        _online[caller] = time.time()
        return 200, {"roster": t["roster"], "box": seal_for_team({"answers": list(t["answers"].values()), "proposals": list(t["proposals"].values()), "addresses": t["addresses"]})}


def _good_answer(body: Dict) -> bool:
    return (isinstance(body.get("id"), str) and len(body["id"]) == 16 and isinstance(body.get("version"), int) and body.get("status") in ("approved", "declined", "deleted")
            and isinstance(body.get("question"), str) and len(body["question"]) <= Q_LEN and isinstance(body.get("answer"), str) and len(body["answer"]) <= A_LEN and isinstance(body.get("by"), str))


def _merge(t: Dict, got: Dict, sender: str) -> None:
    for doc in (got.get("answers") or [])[:MAX_ANSWERS * 2]:
        body = _signed_by("answer", doc, t["admin"])
        if body and body.get("team") == t["id"] and _good_answer(body) and body["version"] > t["answers"].get(body["id"], {"body": {"version": 0}})["body"]["version"]:
            was = t["answers"].get(body["id"], {}).get("body", {}).get("question", "")
            t["answers"][body["id"]] = doc
            if body["status"] != "declined":
                log("received", f"Received {'an approved' if body['status'] == 'approved' else 'a deleted'} answer: {body['question'] or was or body['id']}, version {body['version']}", body["by"])
    keys = {m["id"]: m["key"] for m in _members(t)}
    for doc in (got.get("proposals") or [])[:MAX_PROPOSALS]:
        author = doc.get("body", {}).get("author") if isinstance(doc, dict) and isinstance(doc.get("body"), dict) else None
        body = _signed_by("proposal", doc, keys.get(author, "")) if author in keys else None
        if (body and body.get("team") == t["id"] and _good_answer({**body, "version": 1, "status": "approved", "by": ""}) and body["id"] not in t["answers"]
                and body["id"] not in t["proposals"] and len(t["proposals"]) < MAX_PROPOSALS):
            t["proposals"][body["id"]] = doc
    t["proposals"] = {i: d for i, d in t["proposals"].items() if i not in t["answers"] and d["body"]["author"] in keys}
    for i, a in (got.get("addresses") or {}).items():
        if i in keys and i != p2p.node_id() and i not in t["addresses"] and isinstance(a, str):
            try:
                t["addresses"][i] = p2p.normal_address(a)
            except p2p.PeerError:
                pass


def _sync_member(member: Dict) -> None:
    pid = member["id"]
    places = [a for a in (p2p._seen.get(pid, {}).get("address"), _load().get("addresses", {}).get(pid)) if a]
    for address in dict.fromkeys(places):
        try:
            if p2p.hello(address)["id"] != pid:
                continue
            got = p2p._get(address, "/p2p/team/state", pid)
        except p2p.PeerError:
            continue
        with _lock:
            t = _load()
            if not t.get("id"):
                return
            try:
                if not _take_roster(t, got.get("roster")):
                    return
            except LookupError:
                _forget(t, removed=True)
                return
            t["addresses"][pid] = address
            if "box" in got:
                try:
                    _merge(t, _unseal(base64.b64decode(t["secret"]), got["box"], _about(t["id"], t["roster"]["body"]["epoch"])), pid)
                except (ValueError, KeyError, TypeError, AttributeError):
                    pass  # they are a version behind us; they will catch up
            _save(t)
            _link_peers(t)
        _online[pid] = time.time()
        return


def sync() -> None:
    t = _load()
    if t.get("id"):
        for m in _members(t):
            if m["id"] != p2p.node_id():
                _sync_member(m)


def p2p_sync(db_path: str) -> None:
    sync()
    threading.Thread(target=lambda: p2p.sync_all(db_path), daemon=True).start()


def loop(stop: threading.Event) -> None:
    while not stop.wait(20):
        try:
            sync()
        except Exception as e:  # keep going; the next round tries again
            print(f"  [Team] sync problem: {e}")


# ---------- answers ----------
def _decide(t: Dict, item: str, question: str, answer: str, by: str, status: str, title: str = "") -> None:
    old = t["answers"].get(item, {"body": {"version": 0}})["body"]
    t["answers"][item] = _sign("answer", {"team": t["id"], "id": item, "version": old["version"] + 1, "status": status, "by": by, "at": p2p.now(),
                                          "question": question if status == "approved" else "", "answer": answer if status == "approved" else ""})
    t["proposals"].pop(item, None)
    log(status, f"{status.capitalize()} the answer: {question or title or item}, version {old['version'] + 1}{', suggested by ' + by if by and by != p2p._node_name() else ''}", p2p._node_name())


def suggest(question: str, answer: str) -> str:
    """The admin's own answers are approved at once; everyone else's wait for the admin."""
    question, answer = _text(question, Q_LEN, "a question or topic"), _text(answer, A_LEN, "an answer")
    with _lock:
        t = _team()
        item = secrets.token_hex(8)
        if t["admin"] == p2p.public_key():
            if sum(d["body"]["status"] == "approved" for d in t["answers"].values()) >= MAX_ANSWERS:
                raise ValueError(f"A team can have up to {MAX_ANSWERS} answers. Delete one first.")
            _decide(t, item, question, answer, p2p._node_name(), "approved")
            _save(t)
            return "approved"
        if sum(d["body"]["author"] == p2p.node_id() for d in t["proposals"].values()) >= 30:
            raise ValueError("You have 30 suggestions waiting. Ask your admin to look at them first.")
        log("suggested", f"Suggested an answer: {question}", p2p._node_name())
        t["proposals"][item] = _sign("proposal", {"team": t["id"], "id": item, "author": p2p.node_id(), "question": question, "answer": answer, "at": p2p.now()})
        _save(t)
        return "waiting"


def decide(item: str, status: str, question: str = "", answer: str = "") -> None:
    with _lock:
        t = _admin()
        if item in t["proposals"]:
            b = t["proposals"][item]["body"]
            by = next((m["name"] for m in _members(t) if m["id"] == b["author"]), "")
        elif item in t["answers"]:
            b = t["answers"][item]["body"]
            by = b["by"]
        else:
            raise ValueError("That answer is no longer there.")
        if status not in ("approved", "declined", "deleted"):
            raise ValueError("Unknown choice.")
        q = _text(question or b["question"], Q_LEN, "a question or topic") if status == "approved" else ""
        a = _text(answer or b["answer"], A_LEN, "an answer") if status == "approved" else ""
        _decide(t, item, q, a, by, status, b["question"])
        _save(t)


_STOP = set("about also could does from have here into just like make more need over please should some tell than that their them then there these they this those want were what when where which will with would your avec dans pour quel quelle comment est-ce les des une".split())


def _words(text: str) -> set:
    cjk = set(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]{2}", text))
    return {w[:6] for w in re.findall(r"[^\W\d_]{3,}|\d{2,}", text.lower()) if w not in _STOP and w not in ("the", "and", "for", "are", "can", "how", "our", "you", "who", "why", "was", "has", "not", "but", "any", "all")} | cjk


def find(question: str, limit: int = 2) -> List[Dict]:
    """Approved answers that fit a question. The match has to be clear, or nothing is used."""
    t = _load()
    asked = _words(question[-2000:])
    if not t.get("id") or not asked:
        return []
    good = [d["body"] for d in t["answers"].values() if d["body"]["status"] == "approved"]
    seen = {}
    for b in good:
        for w in _words(b["question"] + " " + b["answer"]):
            seen[w] = seen.get(w, 0) + 1
    out = []
    for b in good:
        topic, body = _words(b["question"]), _words(b["answer"])
        hit = sum(1.0 for w in asked & topic) + sum(.35 for w in (asked & body) - topic)
        share = len(asked & topic) / max(1, min(len(topic), len(asked)))
        rare = any(seen.get(w, 0) <= max(1, len(good) // 4) for w in asked & topic)
        if hit >= 1 and share >= .34 and (rare or share >= .6):
            out.append((hit * (.5 + share), b))
    out.sort(key=lambda x: -x[0])
    return [{"question": b["question"], "answer": b["answer"], "by": b["by"]} for s, b in out[:limit] if s >= out[0][0] * .6]


PICK = {"type": "object", "properties": {"numbers": {"type": "array", "items": {"type": "integer"}, "maxItems": 2}}, "required": ["numbers"]}
PICK_ASK = ("You match a message from an employee with their company's approved answers. "
            "Give the numbers of the approved answers that contain what is needed to reply. The words can differ, and so can the language. Give an empty list if none of them does. "
            "Read the text in brackets too: a message about one day, one amount or one case is answered by the note that gives the general rule. "
            "For example, 'Can I come on Tuesday?' is answered by the note with opening hours, and 'Can I leave early?' by the note about working time.")
GAP = "Your team has no approved answer for that yet, so I won't guess. If you know it, add it below so everyone has it."


# Short factual questions about "us". Requests to write, plan or advise don't match, so they still go to the model.
_OURS = re.compile(r"^\W*(?:hi|hello|hey|please|and|so|bonjour)?\W*(?:(?:who|when|where|which|do|does|did|are|is|can|have|has)\b.*\b(?:we|our|us)\b|what(?:'s| is| are| was| time| day)\b.*\b(?:we|our|us)\b|how (?:much|many|long|often)\b.*\b(?:we|our|us)\b"
                   r"|(?:qui|quand|où|quel(?:le)?s?|combien|est-ce qu|a-t-on|avons|sommes|ouvrons)\w*\b.*\b(?:nous|notre|nos|on)\b|(?:avons|sommes|ouvrons|acceptons|faisons)-nous\b)", re.I | re.S)


def has_answers() -> bool:
    return any(d["body"]["status"] == "approved" for d in _load().get("answers", {}).values())


def cannot_answer(question: str, seen: str) -> bool:
    """True for a factual question about the company when nothing in the conversation or in what the person saved could answer it."""
    if len(question) > 200 or not _OURS.search(question) or re.search(r"\b(write|draft|plan|joke|ideas?|suggest|imagine|story|écris|rédige)\b|\b(can|could|will) (you|we|i)\b", question, re.I):
        return False
    asked = _words(question)
    return bool(asked) and len(asked & _words(seen)) < max(1, len(asked) / 2)


def lookup(question: str, before: str, model: str) -> List[Dict]:
    """Approved answers that fit a question. The local model matches by meaning."""
    t = _load()
    good = [d["body"] for d in t.get("answers", {}).values() if d["body"]["status"] == "approved"] if t.get("id") else []
    if not good or not question.strip() or len(question) > 3000:
        return []
    asked = _words(question)
    good.sort(key=lambda b: (-len(asked & _words(b["question"] + " " + b["answer"])), b["question"]))
    good = good[:40]
    try:
        # Small models miss some matches depending on the order of the list, so an empty result is checked once in the other order.
        picked = _pick(good, question, before, model) or _pick(good[::-1], question, before, model)
    except (OSError, ValueError, KeyError, TypeError):
        return find(question)
    return [{"question": b["question"], "answer": b["answer"], "by": b["by"]} for b in picked]


def _pick(good: List[Dict], question: str, before: str, model: str) -> List[Dict]:
    from node_setup import ollama_url
    listed = "\n".join(f"{i}. {b['question']} ({' '.join(b['answer'].split())[:300]})" for i, b in enumerate(good, 1))
    body = {"model": model, "stream": False, "think": False, "format": PICK, "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 60},
            "messages": [{"role": "system", "content": PICK_ASK},
                         {"role": "user", "content": f"APPROVED ANSWERS\n{listed}\n\n" + (f"EARLIER MESSAGE\n{before[:400]}\n\n" if before else "") + f"MESSAGE\n{question}"}]}
    for attempt in (body, {k: v for k, v in body.items() if k != "think"}):  # some models refuse "think"
        try:
            req = urllib.request.Request(ollama_url() + "/api/chat", data=json.dumps(attempt).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                numbers = json.loads(json.loads(r.read())["message"]["content"])["numbers"]
            return [good[n - 1] for n in dict.fromkeys(numbers) if isinstance(n, int) and 1 <= n <= len(good)][:2]
        except urllib.error.HTTPError as e:
            if e.code != 400 or "think" not in attempt:
                raise
    return []


# ---------- for the page ----------
def status() -> Dict:
    t = _load()
    if not t.get("id"):
        j = _joining
        return {"team": None, "removed_from": t.get("removed_from", ""), "name": p2p._node_name(), "joining": {k: j[k] for k in ("team", "by", "number", "state")} if j else None}
    me, admin_id = p2p.node_id(), p2p.id_for_key(t["admin"])
    admin = admin_id == me
    names = {m["id"]: m["name"] for m in _members(t)}
    invite = t.get("invite")
    if not admin or not invite or invite["until"] < time.time():
        invite = None
    show = lambda b, **k: {"id": b["id"], "question": b["question"], "answer": b["answer"], "at": b["at"], **k}
    return {
        "team": t["name"], "admin": admin, "sharing": bool(p2p._running), "name": p2p._node_name(),
        "invite": {"code": "-".join(invite["code"][i:i + 4] for i in range(0, 16, 4)), "minutes": max(1, round((invite["until"] - time.time()) / 60))} if invite else None,
        "asking": [{"id": i, "name": w["name"], "number": w["number"], "again": i in names} for i, w in _pending(t).items() if w["state"] == "waiting" and w["number"]] if admin else [],
        "members": [{"id": m["id"], "name": m["name"], "me": m["id"] == me, "admin": m["id"] == admin_id, "online": m["id"] == me or time.time() - _online.get(m["id"], 0) < 75,
                     "seen": int(time.time() - _online[m["id"]]) if m["id"] in _online else None} for m in _members(t)],
        "answers": sorted((show(d["body"], by=d["body"]["by"]) for d in t["answers"].values() if d["body"]["status"] == "approved"), key=lambda a: a["question"].lower()),
        "waiting": sorted((show(d["body"], by=names.get(d["body"]["author"], ""), mine=d["body"]["author"] == me) for d in t["proposals"].values() if admin or d["body"]["author"] == me), key=lambda a: a["at"]),
    }
