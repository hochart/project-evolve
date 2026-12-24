"""What the user asked Evolve to remember about them. One small private file on this computer: never shared with other nodes."""
import json
import re
import secrets
import threading
import time
import urllib.request
from pathlib import Path
from typing import Dict, List

from node_setup import ollama_url

FILE = Path(__file__).resolve().parent / "about_me.json"
LIMIT, LENGTH = 100, 300
_lock = threading.Lock()
SECRET = re.compile(r"\b(?:\d[ -]?){13,19}\b|\b(?:sk|pk|ghp|gho|sb_secret|AIza)[-_A-Za-z0-9]{16,}|\b(?:password|passcode|pin code|mot de passe)\b\s*(?:is|=|:|est)", re.I)
FACTS = {"type": "object", "required": ["facts"], "properties": {"facts": {"type": "array", "items": {"type": "string"}}}}
ASK = """Read one message a person wrote to their assistant. List facts about the person that will still be true and useful in a month:
who they are, their work or business, where they live, people around them, and how they like answers.
Leave out what they want done right now, questions, problems they are fixing, feelings of the moment, and anything they did not say.
Write each fact as a short sentence starting with "You", for example "You run a cycling club in Leeds". Most messages contain none: then give an empty list.
Answer only with JSON: {"facts": []}"""


def _read() -> Dict:
    try:
        got = json.loads(FILE.read_text(encoding="utf-8"))
        items = [{"id": str(i["id"]), "text": str(i["text"])[:LENGTH], "added": float(i.get("added") or 0)} for i in got["items"] if isinstance(i, dict) and i.get("text")]
        return {"on": got.get("on") is not False, "cloud": got.get("cloud") is True, "items": items[:LIMIT]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"on": True, "cloud": False, "items": []}


def _write(data: Dict) -> Dict:
    tmp = FILE.with_name(FILE.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(FILE)
    return data


def load() -> Dict:
    return _read()


def _text(raw: str) -> str:
    text = re.sub(r"\s+", " ", raw).strip()
    if not text:
        raise ValueError("Write something to remember.")
    if len(text) > LENGTH:
        raise ValueError(f"Keep it under {LENGTH} characters.")
    if SECRET.search(text):
        raise ValueError("Evolve doesn't keep passwords, card numbers or keys. Use a password manager for those.")
    return text


def change(action: str, body: Dict) -> Dict:
    with _lock:
        data = _read()
        if action == "add":
            text = _text(str(body.get("text") or ""))
            if not any(i["text"].lower() == text.lower() for i in data["items"]):
                if len(data["items"]) >= LIMIT:
                    raise ValueError(f"Evolve keeps up to {LIMIT} things. Delete one first.")
                data["items"].append({"id": secrets.token_hex(4), "text": text, "added": time.time()})
        elif action == "edit":
            for i in data["items"]:
                if i["id"] == body.get("id"):
                    i["text"] = _text(str(body.get("text") or ""))
        elif action == "delete":
            data["items"] = [i for i in data["items"] if i["id"] != body.get("id")]
        elif action == "settings":
            data.update({k: body[k] is True for k in ("on", "cloud") if k in body})
        else:
            raise ValueError("Unknown action.")
        return _write(data)


def suggest(text: str, model: str) -> List[str]:
    """Ask the local model whether a message says something worth keeping. Nothing is saved here: the user decides."""
    text = text.strip()[:1500]
    if not text or not model or SECRET.search(text) or not _read()["on"]:
        return []
    body = {"model": model, "stream": False, "format": FACTS, "options": {"temperature": 0, "num_ctx": 4096},
            "messages": [{"role": "system", "content": ASK}, {"role": "user", "content": f"MESSAGE\n{text}"}]}
    req = urllib.request.Request(ollama_url() + "/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            facts = json.loads(json.loads(resp.read())["message"]["content"])["facts"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    words = lambda t: {w[:5] for w in re.findall(r"\w{4,}", t.lower())} - {"your", "that", "have", "with", "from", "this"}
    said, known, out = words(text), [words(i["text"]) for i in _read()["items"]], []
    wish = re.search(r"\bI (?:always |really )?(?:prefer|want) ((?:short |long |simple |your )?(?:answers|replies)[^.!?,;\n]{0,80}|[^.!?,;\n]{0,40}(?:answers|replies))", text, re.I)
    if wish and isinstance(facts, list):  # easy for the model to miss, and the most useful thing to keep
        facts = [f for f in facts if "prefer" not in str(f).lower()] + [f"You prefer {wish.group(1).strip()}"]
    for f in facts if isinstance(facts, list) else []:
        f = re.sub(r"\s+", " ", str(f)).strip()
        w = words(f)
        if not w or len(f) > LENGTH or SECRET.search(f) or len(w & said) < len(w) * .6:  # must come from what the person wrote
            continue
        if set(re.findall(r"\d+", f)) - set(re.findall(r"\d+", text)) or any(len(w & k) >= len(w) * .75 for k in known):
            continue
        if f not in out:
            out.append(f)
    return out[:3]
