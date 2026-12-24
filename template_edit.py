"""Change the words, prices, hours and colours of a website template without letting the model touch the design."""
import copy
import json
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

from node_setup import ollama_url

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
SCHEMA = {
    "type": "object", "required": ["changes", "reply"],
    "properties": {
        "changes": {"type": "array", "items": {
            "type": "object", "required": ["path", "value"],
            "properties": {"path": {"type": "string"}, "value": {"type": "string"}}}},
        "reply": {"type": "string"},
    },
}
RULES = """You edit the content of a finished website. You get every editable field as "path = value", then a request.
Answer with JSON: {"changes": [{"path": "...", "value": "..."}], "reply": "one short sentence saying what you changed"}.
- Return only the fields that must change. Copy each path exactly. Give the complete new value of each field.
- If a name changes, change it in every field where the old one appears.
- To remove a list item, use its path, for example menus.0.items.2, with the value DELETE.
- To add a list item, use the next number and give all its fields, for example menus.0.items.4.name.
- Keep the existing language, tone and price format unless asked. Never invent awards, reviews or facts.
- You cannot change the layout, add sections or add images. If asked for that, return no changes and say so in the reply."""


def load(template_id: str) -> Dict:
    known = {p.stem for p in TEMPLATE_DIR.glob("*.html")}
    if template_id not in known:
        raise ValueError("That template doesn't exist.")
    data = json.loads((TEMPLATE_DIR / f"{template_id}.json").read_text(encoding="utf-8"))
    return {"html": (TEMPLATE_DIR / f"{template_id}.html").read_text(encoding="utf-8"), **data}


def flatten(value, path="") -> List[Tuple[str, str]]:
    if isinstance(value, dict):
        return [x for k, v in value.items() for x in flatten(v, f"{path}.{k}" if path else k)]
    if isinstance(value, list):
        return [x for i, v in enumerate(value) for x in flatten(v, f"{path}.{i}")]
    return [(path, str(value))]


def apply_changes(content: Dict, changes: List[Dict], themes: Dict[str, str]) -> Tuple[Dict, List[str]]:
    """Apply only changes that fit the existing structure. Anything else is ignored."""
    new, done, removals = copy.deepcopy(content), [], []
    for ch in changes[:200]:
        path, value = str(ch.get("path", "")), str(ch.get("value", "")).strip()[:2000]
        keys, node = path.split("."), new
        try:
            for i, k in enumerate(keys[:-1]):
                if isinstance(node, list):
                    n = int(k)
                    if n == len(node) and 0 < n < 60 and isinstance(node[0], dict):  # a new item shaped like the first one
                        node.append({a: ([] if isinstance(b, list) else "") for a, b in node[0].items()})
                    if n < 0:
                        continue
                    node = node[n]
                else:
                    node = node[k]
            last = keys[-1]
            if isinstance(node, list):
                if value == "DELETE" and 0 <= int(last) < len(node):
                    removals.append((path, node, node[int(last)]))
                continue
            if last not in node or not isinstance(node[last], str) or node[last] == value:
                continue
            if last == "theme" and len(keys) == 1:
                value = value.lower()
                if value not in themes or value == node[last]:
                    continue
            node[last] = value
            done.append(path)
        except (ValueError, KeyError, IndexError, TypeError):
            continue
    for path, items, item in removals:
        if len(items) > 1:
            items.remove(item)
            done.append(path)
    return new, done


def edit(payload: Dict, call_cloud) -> Dict:
    content, themes = payload.get("content"), payload.get("themes") or {}
    request = str(payload.get("request") or "").strip()[:4000]
    if not isinstance(content, dict) or not isinstance(themes, dict) or not request:
        raise ValueError("Nothing to change.")
    fields = "\n".join(f"{p} = {json.dumps(v, ensure_ascii=False)}" for p, v in flatten(content))
    if len(fields) > 60000:
        raise ValueError("This page has too much text to edit here.")
    system = RULES
    if themes:
        system += "\n- theme is the colour scheme. Allowed values: " + ", ".join(f"{k} ({v})" for k, v in themes.items()) + "."
    messages = [{"role": "system", "content": system}, {"role": "user", "content": f"FIELDS\n{fields}\n\nREQUEST\n{request}"}]
    key, provider = payload.get("api_key") or "", payload.get("provider") or ""
    if key and provider:
        try:
            raw = call_cloud(messages, provider, key)[1]["reply"]
        except Exception as e:
            raise ValueError(f"Your {provider} API key returned an error: {str(e).replace(key, '[key]')}") from e
        raw = raw[raw.find("{"):raw.rfind("}") + 1]
    else:
        body = {"model": payload.get("model") or "", "messages": messages, "stream": False, "format": SCHEMA,
                "options": {"temperature": 0, "num_ctx": 16384}}
        req = urllib.request.Request(ollama_url() + "/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                raw = json.loads(resp.read())["message"]["content"]
        except OSError as e:
            raise ValueError("The model didn't answer. Check that Ollama is running, or choose another model.") from e
    try:
        answer = json.loads(raw)
        new, done = apply_changes(content, answer["changes"], themes)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError("The model's answer couldn't be used. Try again, or choose a larger model.") from e
    reply = str(answer.get("reply") or "").strip()[:500]
    if not done:
        reply = reply if not answer["changes"] and reply else "I couldn't find that on this page. I can change its words, prices, hours and colours."
    return {"content": new, "changed": done, "reply": reply or "Done."}
