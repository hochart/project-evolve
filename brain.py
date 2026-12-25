"""Brain Selection: which AI model suits which kind of work on this computer.

Fixed rules decide, not a model. Evolve only calls a model better when it scored better in our own office test
(tests/office_test.py). Everything else from the Ollama library can be installed too, and says that it wasn't tested.
"""
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

import node_setup

CATALOG = json.loads((Path(__file__).resolve().parent / "catalog.json").read_text(encoding="utf-8"))
TESTED: Dict[str, Dict[str, List[int]]] = CATALOG["office_test"]
PURPOSES = {"writing": "writing emails and texts", "facts": "answering from documents", "sums": "numbers and dates",
            "translate": "translating", "code": "code", "all": "a bit of everything"}
CLEAR = 0.15  # a smaller difference in the test could be chance

_CODE = re.compile(r"\b(cod(e|es|ing)|program(s|ming|mer)?|script|python|javascript|typescript|java|sql|html|css|api|regex|debug|software|function|pytest|bug)\b", re.I)
_TRANSLATE = re.compile(r"\b(translat\w*|tradu\w*|übersetz\w*|languages?|langues?|in(to)? (french|english|spanish|german|chinese|japanese|thai|malay|indonesian|italian|korean|arabic))\b", re.I)
_SUMS = re.compile(r"\b(numbers?|calculat\w*|sums?|invoices?|budgets?|account(ing|s|ant)|percent\w*|prices?|quotes?|finance|tax|excel|spreadsheets?)\b|\d\s*[%+*/×÷-]\s*\d|\d\s*%|how (much|many)|combien", re.I)
_FACTS = re.compile(r"\b(contracts?|documents?|polic(y|ies)|leases?|pdfs?|files?|research|summar\w*|résum\w*|legal|law|insurance|read(ing)?|find|reports?|minutes)\b", re.I)
_WRITING = re.compile(r"\b(writ\w*|emails?|e-mails?|letters?|reply|replies|draft\w*|messages?|posts?|marketing|social|text|texts|content|newsletter|proposals?|rewrite|rephrase|écri\w*|lettre)\b", re.I)


def purpose_of(text: str) -> str:
    """The kind of work a sentence describes, or an empty string."""
    for name, pattern in (("code", _CODE), ("translate", _TRANSLATE), ("sums", _SUMS), ("writing", _WRITING), ("facts", _FACTS)):
        if pattern.search(text):
            return name
    return "all" if re.search(r"\b(every\s?thing|all|anything|bit of|general|mix|don['’]?t know|not sure)\b", text, re.I) else ""


# ---------- the library ----------
def _params(tag: str) -> float:
    m = re.match(r"(?:(\d+)x)?e?([\d.]+)([bm])", tag)
    if not m:
        return 0.0
    return float(m[1] or 1) * float(m[2]) / (1000 if m[3] == "m" else 1)


def _made_for(name: str) -> str:
    if re.search(r"cod(e|er|ing)|devstral|codestral|starcoder|mimo|muse-glimmer|flint", name):
        return "Made for code"
    if re.search(r"translate|^aya|sailor", name):
        return "Made for translation and many languages"
    if "math" in name:
        return "Made for maths"
    if re.search(r"-r1|qwq|reason|think|deepscaler|magistral|marco-o1|exaone-deep", name):
        return "Thinks step by step, so it answers slowly"
    if re.search(r"vl\b|vision|llava|moondream|minicpm-v|molmo", name):
        return "Made for pictures. Evolve only uses its text side"
    return "General use"


def library() -> List[Dict]:
    out = []
    for name, tags in CATALOG["models"].items():
        for tag in tags.split(","):
            mid = f"{name}:{tag}"
            exact = CATALOG["size_gb"].get(mid)
            out.append({"id": mid, "name": f"{name} {tag}", "size_gb": exact or round(_params(tag) * 0.62 + 0.3, 1), "about_size": exact is None,
                        "about": _made_for(name), "business": name not in CATALOG["not_for_business"]})
    return out


_SIZES = {m["id"]: m["size_gb"] for m in library()}


def known(model: str) -> bool:
    return model in _SIZES


def exact_size(model: str) -> float:
    """Download size in GB, asked from Ollama's own library."""
    if not known(model):
        raise ValueError("That model isn't in the list.")
    from easy_setup import _tls
    name, tag = model.split(":")
    req = urllib.request.Request(f"https://registry.ollama.ai/v2/library/{name}/manifests/{tag}", headers={"Accept": "application/vnd.docker.distribution.manifest.v2+json"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=_tls()) as r:
            return round(sum(x["size"] for x in json.loads(r.read(1_000_000))["layers"]) / 1e9, 1)
    except urllib.error.HTTPError as e:
        raise ValueError("Ollama no longer offers this model." if e.code == 404 else "Ollama's library isn't answering. Try again later.") from None
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("Ollama's library can't be reached. Check your internet connection.") from None


def check(model: str) -> Dict:
    """What someone should know before downloading a model."""
    size = exact_size(model)
    hw = node_setup.hardware_report()
    entry = next(m for m in library() if m["id"] == model)
    return {**entry, "size_gb": size, "about_size": False, "disk_free_gb": hw["disk_free_gb"], "tested": model in TESTED,
            "rating": node_setup.rate_model({"size_gb": size}, hw, hw["disk_free_gb"]), "page": f"https://ollama.com/library/{model.split(':')[0]}"}


def full_list() -> List[Dict]:
    hw = node_setup.hardware_report()
    return [{**m, "rating": node_setup.rate_model(m, hw, hw["disk_free_gb"]), "tested": m["id"] in TESTED} for m in library()]


# ---------- advice ----------
def _score(model: str, purpose: str) -> Optional[float]:
    t = TESTED.get(model)
    if not t:
        return None
    if purpose == "code":
        return None
    parts = list(t.values()) if purpose == "all" else [t[purpose]]
    return sum(a for a, _ in parts) / sum(b for _, b in parts)


def _size(model: str) -> float:
    return _SIZES.get(model, 0)


def _fits(model: str, hw: Dict) -> bool:
    return node_setup.rate_model({"size_gb": _size(model)}, hw, hw["disk_free_gb"] + 10 ** 6) == "good"


def best(purpose: str, hw: Dict, have: List[str]) -> Optional[str]:
    """The tested model for this work that runs well here. Between equals, the better all-rounder, then the smaller and quicker one."""
    room = lambda m: m in have or hw["disk_free_gb"] >= _size(m) + 5
    if purpose == "code":
        return next((m for m in CATALOG["code_order"] if _fits(m, hw) and room(m)), None)
    able = [m for m in TESTED if _fits(m, hw) and room(m)]
    if not able:
        return None
    top = max(_score(m, purpose) for m in able)
    close = [m for m in able if top - _score(m, purpose) < 0.1]
    overall = max(_score(m, "all") for m in close)
    return min((m for m in close if overall - _score(m, "all") < 0.05), key=_size)


def _names() -> Dict[str, str]:
    return {m["id"]: m["name"] for m in node_setup.model_list.models()}


def advise(said: str) -> Dict:
    purpose = said if said in PURPOSES else purpose_of(said)
    if not purpose:
        return {"purpose": "", "reply": "I'm not sure I understood. Is it mostly writing, documents, numbers, translating or code?"}
    hw, names = node_setup.hardware_report(), _names()
    have = [m["name"] for m in node_setup.installed_models() or []]
    pick = best(purpose, hw, have)
    extra = [m for m in CATALOG["worth_trying"][purpose] if m != pick and _fits(m, hw) and (m in have or hw["disk_free_gb"] >= _size(m) + 5)][:2]
    tried = TESTED.get(pick or "", {}).get(purpose)
    why = ""
    if pick and purpose == "code":
        why = "It is made for writing code, and it is the largest of its family that runs well on this computer."
    elif pick and tried:
        why = f"It got {tried[0]} of {tried[1]} right in our own test for this, and it runs well on this computer."
    elif pick:
        t = list(TESTED[pick].values())
        why = f"It got {sum(a for a, _ in t)} of {sum(b for _, b in t)} right in our own office test, and it runs well on this computer."
    card = lambda m: {"id": m, "name": names.get(m, m.replace(":", " ")), "size_gb": _size(m), "have": m in have, "tested": m in TESTED, "about": _made_for(m.split(":")[0])}
    return {"purpose": purpose, "for": PURPOSES[purpose], "pick": card(pick) if pick else None, "why": why, "extra": [card(m) for m in extra]}


def tip(text: str, mode: str, model: str) -> Optional[Dict]:
    """A better brain for this very request, only when our own test shows a clear difference on work this computer can do."""
    purpose = "code" if mode == "code" else purpose_of(text[:400])
    if purpose in ("", "all") or len(text) < 8:
        return None
    hw = node_setup.hardware_report()
    have = [m["name"] for m in node_setup.installed_models() or []]
    pick = best(purpose, hw, have)
    if not pick or pick == model:
        return None
    if purpose == "code":
        if _made_for(model.split(":")[0]) == "Made for code" or not re.search(r"\b(write|fix|build|create|debug|make|refactor|script|function)\b", text, re.I):
            return None
        why = "It is made for writing code."
    else:
        now, then = _score(model, purpose), _score(pick, purpose)
        if now is None or then - now < CLEAR:
            return None
        a, b = TESTED[pick][purpose], TESTED[model][purpose]
        why = f"In our own test it got {a[0]} of {a[1]} right, and the one you are using got {b[0]}."
    return {"purpose": purpose, "for": PURPOSES[purpose], "id": pick, "name": _names().get(pick, pick), "size_gb": _size(pick), "have": pick in have, "why": why}
