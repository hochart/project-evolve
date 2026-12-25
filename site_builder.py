"""Build and change websites by chat.

The model never writes the page. It writes content and picks from fixed style choices; site_design.py draws the result. So a
small local model can't break the layout, every change keeps the rest as it was, and the page works without internet.
"""
import base64
import copy
import io
import json
import re
import secrets
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import site_design as design
from node_setup import ollama_chat
from template_edit import apply_changes, flatten

SITES = Path(__file__).resolve().parent / "sites"
RULES = SITES / "design_rules.json"
MAX_IMAGE = 4 * 1024 * 1024
KINDS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
STYLE = {"palette": design.PALETTES, "font": design.FONT_SETS, "art": design.ARTS, "layout": design.LAYOUTS, "tone": design.TONES,
         "corners": {"soft": "slightly rounded", "square": "sharp"}}
START = {"palette": "cobalt", "font": "modern", "art": "arcs", "layout": "split", "tone": "brand", "corners": "soft"}
DETAILS = ("email", "phone", "address")


def blank() -> Dict:
    return {"name": "", "lang": "en", "order": ["hero", "services", "contact"], "style": dict(START), "details": dict.fromkeys(DETAILS, ""),
            "words": {}, "pages": [], **copy.deepcopy(design.SECTIONS)}


def clean(raw: Dict, base: Optional[Dict] = None) -> Dict:
    """Keep only known fields with valid values. Everything a model returns goes through here."""
    base = base or blank()
    text = lambda v, n=1500: str(v).strip()[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
    site = blank()
    site["name"] = text(raw.get("name"), 80) or base["name"]
    lang = text(raw.get("lang"), 12)
    site["lang"] = lang if re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", lang) else base["lang"]
    order = raw.get("order")
    order = re.split(r"[\s,]+", order) if isinstance(order, str) else order if isinstance(order, list) else []
    site["order"] = list(dict.fromkeys(s for s in order if isinstance(s, str) and s in design.SECTIONS)) or base["order"]
    style = raw.get("style") if isinstance(raw.get("style"), dict) else {}
    site["style"] = {k: v if (v := text(style.get(k)).lower()) in options else base["style"][k] for k, options in STYLE.items()}
    details = raw.get("details") if isinstance(raw.get("details"), dict) else {}
    site["details"] = {k: text(details.get(k), 200) for k in DETAILS}
    if site["details"]["email"] and not re.fullmatch(r"[^@\s,?&]+@[^@\s,?&]+\.[^@\s,?&]+", site["details"]["email"]):
        site["details"]["email"] = ""
    words = raw.get("words") if isinstance(raw.get("words"), dict) else {}
    site["words"] = {k: text(words.get(k), 160) for k in design.WORDS if text(words.get(k))}
    for p in raw.get("pages") if isinstance(raw.get("pages"), list) else []:
        if isinstance(p, dict) and text(p.get("menu"), 40) and len(site["pages"]) < 12:
            taken = {s for q in site["pages"] for s in q["sections"]}
            inside = p.get("sections")
            inside = re.split(r"[\s,]+", inside) if isinstance(inside, str) else inside if isinstance(inside, list) else []
            site["pages"].append({"menu": text(p["menu"], 40), "title": text(p.get("title"), 160), "text": text(p.get("text"), 8000), "image": text(p.get("image"), 80),
                                  "sections": list(dict.fromkeys(s for s in inside if isinstance(s, str) and s in design.SECTIONS and s != "hero" and s not in taken))})
    moved = {s for p in site["pages"] for s in p["sections"]}
    site["order"] = [s for s in site["order"] if s not in moved] or ["hero"]
    for name, shape in design.SECTIONS.items():
        got = raw.get(name) if isinstance(raw.get(name), dict) else {}
        for k, default in shape.items():
            if isinstance(default, list):
                rows = got.get(k) if isinstance(got.get(k), list) else []
                site[name][k] = [{f: text(i.get(f)) for f in default[0]} for i in rows[:40] if isinstance(i, dict)] or copy.deepcopy(default)
            else:
                site[name][k] = text(got.get(k))
    return site


# ---------- files ----------
def _dir(site_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", site_id or ""):
        raise ValueError("That website doesn't exist.")
    return SITES / site_id


def _versions(folder: Path) -> List[int]:
    return sorted(int(p.stem[1:]) for p in folder.glob("v*.json") if p.stem[1:].isdigit())


def _load(site_id: str, v: int = 0) -> Tuple[Dict, int, int]:
    folder = _dir(site_id)
    have = _versions(folder)
    v = v or (have[-1] if have else 0)
    if v not in have:
        raise ValueError("That version doesn't exist any more.")
    return clean(json.loads((folder / f"v{v}.json").read_text(encoding="utf-8"))), v, have[-1]


def _save(site_id: str, site: Dict) -> int:
    folder = _dir(site_id)
    folder.mkdir(parents=True, exist_ok=True)
    v = (_versions(folder) or [0])[-1] + 1
    tmp = folder / "new.tmp"
    tmp.write_text(json.dumps(site, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(folder / f"v{v}.json")
    (folder / "index.html").write_text(design.render(site, lambda n: _picture(site_id, n)), encoding="utf-8")
    return v


def _pictures(site_id: str) -> List[str]:
    folder = _dir(site_id) / "images"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _picture(site_id: str, name: str) -> str:
    if name not in _pictures(site_id):
        return ""
    kind = {v: k for k, v in KINDS.items()}[name.rsplit(".", 1)[1]]
    return f"data:{kind};base64,{base64.b64encode((_dir(site_id) / 'images' / name).read_bytes()).decode()}"


def add_image(site_id: str, name: str, data: str) -> Dict:
    m = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", data or "")
    if not m:
        raise ValueError("Use a JPG, PNG or WebP picture.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > MAX_IMAGE:
        raise ValueError("That picture is too large.")
    if not raw.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n", b"RIFF")):
        raise ValueError("That file isn't a picture.")
    site_id = site_id or secrets.token_hex(6)
    folder = _dir(site_id) / "images"
    folder.mkdir(parents=True, exist_ok=True)
    have = _pictures(site_id)
    if len(have) >= 40:
        raise ValueError("A website can have up to 40 pictures.")
    stem = re.sub(r"[^a-z0-9]+", "-", name.rsplit(".", 1)[0].lower()).strip("-")[:40] or "photo"
    final, n = f"{stem}.{KINDS[m.group(1)]}", 2
    while final in have:
        final, n = f"{stem}-{n}.{KINDS[m.group(1)]}", n + 1
    (folder / final).write_bytes(raw)
    return {"id": site_id, "name": final}


def rules() -> List[str]:
    try:
        got = json.loads(RULES.read_text(encoding="utf-8"))
        return [str(r) for r in got][:30] if isinstance(got, list) else []
    except (OSError, ValueError):
        return []


def set_rules(add: str = "", remove: str = "") -> List[str]:
    have = [r for r in rules() if r != remove]
    add = re.sub(r"\s+", " ", add).strip()[:200]
    if add and add not in have:
        if len(have) >= 30:
            raise ValueError("You already have 30 rules. Remove one first.")
        have.append(add)
    SITES.mkdir(exist_ok=True)
    RULES.write_text(json.dumps(have, ensure_ascii=False, indent=1), encoding="utf-8")
    return have


def samples() -> List[Dict]:
    out = []
    for label, name, palette, font, art, layout, tone, corners, title, text, button in design.SAMPLES:
        style = {"palette": palette, "font": font, "art": art, "layout": layout, "tone": tone, "corners": corners}
        site = {**blank(), "name": name, "style": style, "hero": {"title": title, "text": text, "button": button, "image": ""}}
        out.append({"label": label, "style": style, "html": design.render(site, lambda n: "")})
    return out


def listing() -> Dict:
    out = []
    for folder in SITES.iterdir() if SITES.is_dir() else []:
        try:
            site, v, _ = _load(folder.name)
            out.append({"id": folder.name, "name": site["name"], "v": v, "updated": (folder / f"v{v}.json").stat().st_mtime})
        except (ValueError, OSError):
            continue
    return {"sites": sorted(out, key=lambda s: -s["updated"]), "rules": rules()}


def view(site_id: str, v: int = 0) -> Dict:
    site, v, latest = _load(site_id, v)
    return {"id": site_id, "v": v, "latest": latest, "name": site["name"], "html": design.render(site, lambda n: _picture(site_id, n))}


def restore(site_id: str, v: int) -> Dict:
    site, _, latest = _load(site_id, v)
    return view(site_id, latest if v == latest else _save(site_id, site))


def delete(site_id: str) -> None:
    folder = _dir(site_id)
    for sub in (folder / "images", folder):
        if sub.is_dir():
            for p in sub.iterdir():
                if p.is_file():
                    p.unlink()
            sub.rmdir()


def bundle(site_id: str) -> Tuple[str, bytes]:
    site, _, _ = _load(site_id)
    used = [n for n in _pictures(site_id) if any(v == n for _, v in flatten(site))]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, page in design.render_files(site, lambda n: f"images/{n}" if n in used else "").items():
            z.writestr(name, page)
        for n in used:
            z.write(_dir(site_id) / "images" / n, f"images/{n}")
    return (re.sub(r"[^A-Za-z0-9]+", "-", site["name"]).strip("-") or "website") + ".zip", buf.getvalue()


# ---------- the model ----------
def _options() -> str:
    show = lambda o: "; ".join(f"{k} = {v[0] if isinstance(v, tuple) else v}" for k, v in o.items())
    return "\n".join(f"- style.{k}: {show(o)}" for k, o in STYLE.items())


def _facts() -> str:
    return """- Never invent facts: no reviews, awards, client names, numbers, years, prices, email, phone or address the person didn't give. Leave those fields empty.
- Write in the customer's language, in plain sentences that say something specific. No slogans that would fit any company.
- Pictures: use only the names listed under PICTURES, in hero.image, about.image or gallery.items. Otherwise leave them empty."""


EXAMPLES = ("Your bike back before dinner", "Two mechanics repair city bikes in a small shop by the station")


def _new_prompt() -> str:
    return f"""You plan a website. Answer only with JSON. A designer has already drawn every section; you choose which ones fit and write the words.
Sections for "order", in the order they should appear, starting with hero:
hero, services (what they offer), prices (or a menu), about, steps (how it works), gallery (only with pictures), faq, hours, booking (a request form), contact.
Use 4 to 6 sections that this business really needs. Fill each section you use. If the person gave prices, use prices. If they gave opening hours, use hours.
{_options()}
Choose the style that suits this business, not a default. Write like the owner talking to one customer. Use a capital letter only at the start of a title and for names.
hero.title: at most 8 words, something only this business could say. For a bicycle repair shop, good: "{EXAMPLES[0]}". Bad: "Quality Bike Services".
hero.text: one sentence with what they make or do, and where. hero.button: the action, 2 or 3 words, like "Order a cake".
about.title: one full sentence made only from what the person told you, for example "{EXAMPLES[1]}". Bad: "Why choose us?" If they told you nothing special, say plainly what they do and for whom.
Section titles: plain words, like "What we fix", "Prices", "Book a repair", "Find us". Bad: "Our Services", "How It Works", "Get in Touch".
Never write: welcome to, why choose, we believe, passion, quality, experience, the freshest, feel free, for any inquiries, savor.
The bicycle examples only show the style. This is a different business, so never reuse them.
services: 3 to 6 items with one sentence each about what the customer gets. "lang" is the language code of the text. If it isn't English, translate every field of "words" too.
{_facts()}"""


def _edit_prompt() -> str:
    return f"""You change a finished website. You get every field as "path = value", then a request.
Answer only with JSON: {{"changes": [{{"path": "...", "value": "..."}}], "reply": "one short sentence saying what you changed"}}.
- Return only the fields that must change, with the complete new value. Copy each path exactly.
- "order" lists the sections on the page. To add, remove or move a section, give the whole new list, for example "hero, about, prices, booking". When you add one, also fill its fields.
- Sections: {", ".join(design.SECTIONS)}. booking is a request form.
- pages are extra pages with their own link in the menu at the top. The last entry in "pages" is always empty: fill its menu, title and text to add a page, for example menu "Our story".
  To move sections to a page, put their names in its "sections", for example "prices, hours", and leave them out of "order". To delete a page, use its path, for example pages.0, with the value DELETE.
- The menu at the top builds itself from the pages and section titles, so it always exists.
- EARLIER IN THE CHAT helps you understand short requests like "yes" or "make it bigger". Do only what the last request asks.
- To remove a list item, use its path, for example services.items.2, with the value DELETE. To add one, use the next number and give all its fields.
{_options()}
- "Darker" means style.tone = dark. "Lighter" means style.tone = light.
- If a name changes, change it everywhere it appears.
{_facts()}
- If the request needs something these fields can't do, return no changes and say so in the reply."""


def _schema() -> Dict:
    s = {"type": "string"}
    obj = lambda props, need=(): {"type": "object", "properties": props, "required": list(need or props)}
    section = lambda shape: obj({k: {"type": "array", "items": obj({f: s for f in v[0]})} if isinstance(v, list) else s for k, v in shape.items()})
    return obj({"name": s, "lang": s, "style": obj({k: {"type": "string", "enum": list(o)} for k, o in STYLE.items()}),
                "order": {"type": "array", "items": {"type": "string", "enum": list(design.SECTIONS)}}, "details": obj({k: s for k in DETAILS}),
                "words": obj({k: s for k in design.WORDS}), **{n: section(shape) for n, shape in design.SECTIONS.items()}},
               ("name", "lang", "style", "order", "details", "hero"))


CHANGES = {"type": "object", "required": ["changes", "reply"], "properties": {"reply": {"type": "string"}, "changes": {"type": "array", "items": {
    "type": "object", "required": ["path", "value"], "properties": {"path": {"type": "string"}, "value": {"type": "string"}}}}}}


def _model(system: str, user: str, schema: Dict, payload: Dict, call_cloud) -> Dict:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    key, provider = payload.get("api_key") or "", payload.get("provider") or ""
    if key and provider:
        if schema is not CHANGES:
            messages[0]["content"] += "\nThe JSON must have this shape:\n" + json.dumps({**blank(), "words": design.WORDS})
        try:
            raw = call_cloud(messages, provider, key)[1]["reply"]
        except Exception as e:
            raise ValueError(f"Your {provider} API key returned an error: {str(e).replace(key, '[key]')}") from e
    else:
        body = {"model": payload.get("model") or "", "messages": messages, "stream": False, "format": schema, "options": {"temperature": 0.4 if schema is not CHANGES else 0, "num_ctx": 16384}}
        try:
            raw = ollama_chat(body, 600)["message"]["content"]
        except urllib.error.HTTPError as e:
            raise ValueError(f"Ollama could not run {body['model']}: {e.read().decode('utf-8', errors='replace')[:200]}") from e
        except OSError as e:
            raise ValueError("The model didn't answer. Check that Ollama is running, or choose another model.") from e
    try:
        got = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        if not isinstance(got, dict):
            raise ValueError
        return got
    except ValueError as e:
        raise ValueError("The model's answer couldn't be used. Try again, or choose a larger model.") from e


def _made_up(site: Dict, given: str) -> None:
    """Contact details reach real people, so keep only the ones that appear in what the person wrote."""
    d, low, digits = site["details"], given.lower(), re.sub(r"\D", "", given)
    if d["email"].lower() not in low:
        d["email"] = ""
    number = re.sub(r"\D", "", d["phone"])
    if len(number) < 5 or number not in digits:
        d["phone"] = ""
    parts = [w for w in re.findall(r"\w+", d["address"].lower())]
    if parts and sum(w in low for w in parts) < len(parts) * .6:
        d["address"] = ""


def _made_up_figures(site: Dict, given: str, before: Optional[Dict] = None) -> None:
    """The same for prices and opening hours: a new figure has to come from the person."""
    digits = set(re.findall(r"\d+", given))
    for section, key in (("prices", "price"), ("hours", "open")):
        old = {i[key] for i in before[section]["items"]} if before else set()
        for i in site[section]["items"]:
            numbers = [n.lstrip("0") or "0" for n in re.findall(r"\d+", i[key])]
            said = {int(d) for d in digits if len(d) < 5}
            if section == "hours":  # "9 to 6" may be written as 9:00 to 18:00
                said |= {h + 12 for h in said if 1 <= h <= 11} | {h - 12 for h in said if 13 <= h <= 23}
            if i[key] not in old and any(int(n) not in said for n in numbers if n != "0"):
                i[key] = ""
        if section == "hours":
            site[section]["items"] = [i for i in site[section]["items"] if i[key]] or [{"day": "", "open": ""}]


MONEY = re.compile(r"(?:(?:from|à partir de|dès)\s+)?(?:(?:US|HK|S|A|NT)?[$€£¥₱฿]|(?:HKD|USD|EUR|SGD|GBP|CHF|JPY)\s?)\s?\d[\d.,]*\d|(?:(?:from|à partir de|dès)\s+)?(?:US|HK|S|A|NT)?[$€£¥₱฿]\s?\d|(?:(?:from|à partir de|dès)\s+)?\d[\d.,]*\s?(?:€|£|¥|₱|฿|HKD|USD|EUR|SGD|GBP|CHF|JPY)", re.I)


def _price_list(offer: str) -> List[Dict]:
    """Read "Sourdough loaf $9, croissant $4" as a price list, so prices never depend on the model."""
    out = []
    for part in re.split(r"[\n;]+|,(?!\d{3}\b)", offer):
        m = MONEY.search(part)
        if m:
            name = re.sub(r"\s+", " ", part[:m.start()] + part[m.end():]).strip(" -:–—.()")
            if name:
                out.append({"name": name[:1].upper() + name[1:120], "text": "", "price": m.group().strip()})
    return out[:40]


_DAY = r"(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:days?)?|every ?day|daily|week ?days|week ?ends?|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|tous les jours)\b"
_TIME = r"\d{1,2}(?:[:.h]\d{2}|h)?(?: ?[ap]\.?m\b\.?)?"
HOURS = re.compile(rf"(?P<day>\b{_DAY}(?:(?: ?(?:to|through|until|and|-|–|,|au|et|à) ?){_DAY})*)[ ,:]*(?:(?:from|de|open|between) )?(?P<open>\b{_TIME} ?(?:to|until|till|and|-|–|à) ?{_TIME})", re.I)


def _opening_hours(request: str) -> List[Dict]:
    """Read "Tuesday to Saturday, 9 to 6", so stated opening hours are never left out."""
    return [{"day": m["day"][:1].upper() + m["day"][1:], "open": m["open"]} for m in HOURS.finditer(request)][:10]


def _no_new_numbers(text: str, digits: set) -> str:
    """Drop sentences with a figure the person never gave."""
    keep = [s for s in re.split(r"(?<=[.!?])\s+", text) if all(n in digits for n in re.findall(r"\d+", s))]
    return " ".join(keep)


def _ground(site: Dict, request: str, known: Dict, pictures: List[str]) -> Dict:
    """Make a first version stick to what the person said. Small models like to fill gaps with likely-sounding facts."""
    digits = set(re.findall(r"\d+", request))
    squash = lambda t: re.sub(r"\W+", " ", t.lower()).strip()
    for name in design.SECTIONS:  # a small model sometimes copies the examples from its instructions
        for k, v in site[name].items():
            for holder, f in [(site[name], k)] if isinstance(v, str) else [(i, f) for i in v for f in i]:
                if any(squash(x) in squash(holder[f]) for x in EXAMPLES) and squash(holder[f]) not in squash(request):
                    holder[f] = ""
    site["contact"]["text"] = site["prices"]["text"] = ""  # always filler: the details and prices are right beside it
    for name in ("hero", "services", "prices", "about", "steps", "faq", "hours", "booking", "contact"):
        for k, v in site[name].items():
            if isinstance(v, str):
                site[name][k] = _no_new_numbers(v, digits)
            else:
                for i in v:
                    for f in ("text", "answer", "caption"):
                        if f in i:
                            i[f] = _no_new_numbers(i[f], digits)
    if not re.search(r"\b(faq|questions?)\b", request, re.I):  # its answers would be guesses about how the business works
        site["order"] = [s for s in site["order"] if s != "faq"]
    if not re.search(r"\b(steps?|process|how (it|to)|étapes?)\b", request, re.I):
        site["order"] = [s for s in site["order"] if s != "steps"]
    for holder in (site["hero"], site["about"], *site["gallery"]["items"]):
        if holder["image"] not in pictures:
            holder["image"] = ""
    stated = _opening_hours(request)
    if stated and not any(i["day"] and i["open"] for i in site["hours"]["items"]):
        site["hours"]["items"] = stated
        site["hours"]["title"] = site["hours"]["title"] or ("Opening hours" if site["lang"].startswith("en") else "Horaires" if site["lang"].startswith("fr") else "")
    if any(i["day"] and i["open"] for i in site["hours"]["items"]) and "hours" not in site["order"]:
        at = next((n for n, x in enumerate(site["order"]) if x in ("booking", "contact")), len(site["order"]))
        site["order"].insert(at, "hours")
    priced = _price_list(str(known.get("offer") or request))
    if priced:
        same = lambda a, b: bool(set(re.findall(r"\w{4,}", a.lower())) & set(re.findall(r"\w{4,}", b.lower())))
        written = [i for i in site["prices"]["items"] + site["services"]["items"] if i["name"]]
        for p in priced:
            p["text"] = next((w["text"] for w in written if w["text"] and same(w["name"], p["name"])), "")
            if MONEY.search(p["text"]):
                p["text"] = ""
        site["prices"]["items"] = priced
        site["prices"]["title"] = site["prices"]["title"] or site["services"]["title"]
        left = [i for i in site["services"]["items"] if i["name"] and not any(same(i["name"], p["name"]) for p in priced)]
        at = site["order"].index("services") if "services" in site["order"] else 1
        order = [s for s in site["order"] if s not in ("prices", "services")]
        site["order"] = order[:at] + (["services"] if left else []) + ["prices"] + order[at:]
        site["services"]["items"] = left or [{"name": "", "text": ""}]
        if left and site["prices"]["title"] == site["services"]["title"]:
            site["prices"]["title"] = "Prices" if site["lang"].startswith("en") else ""
    if known:
        site["details"]["address"] = str(known.get("where") or "")
    return site


PAGE_FOR = {"contact": r"^(contact|find us|contactez|nous trouver)", "prices": r"^(our )?(prices?|pricing|nos tarifs|tarifs)", "hours": r"^(opening )?(hours|horaires)",
            "gallery": r"^(gallery|photos?|galerie)", "booking": r"^(book|booking|reserv|réserv)"}
PAGE_ASK = re.compile(r"\b(?:pages?|onglet)\b", re.I)
PAGE_NEW = re.compile(r"\b(?:add|create|make|new|need|want|include|put|ajoute[rz]?|cr[ée]e[rz]?|nouvelle)\b", re.I)
PAGE_SCHEMA = {"type": "object", "required": ["pages"], "properties": {"pages": {"type": "array", "items": {
    "type": "object", "required": ["menu", "title", "text"], "properties": {k: {"type": "string"} for k in ("menu", "title", "text")}}}}}


def _write_pages(site: Dict, request: str, talk: str, payload: Dict, call_cloud) -> List[Dict]:
    """A separate, simpler question for the model when it didn't add the page it was asked for."""
    facts = {k: site[k] for k in ("name", "details", "hero", "about", "services", "prices")}
    raw = _model(f"""You write new pages for a website. Answer only with JSON: {{"pages": [{{"menu": "...", "title": "...", "text": "..."}}]}}.
- One entry for each page the request asks for. menu is the short name in the menu, in the person's own words. title is the heading.
- text is 2 to 4 plain sentences in the language of the website, using only facts from the request, the chat or the WEBSITE below. Never invent dates, people or history.""",
                 f"WEBSITE\n{json.dumps(facts, ensure_ascii=False)}\n\n{talk}REQUEST\n{request}", PAGE_SCHEMA, payload, call_cloud)
    return [p for p in raw.get("pages") or [] if isinstance(p, dict)][:5] if isinstance(raw.get("pages"), list) else []


def _missing(site: Dict) -> List[str]:
    d, out = site["details"], []
    if not d["email"]:
        out.append("your email, which the request form needs" if "booking" in site["order"] else "your email")
    out += [f"your {k}" for k in ("phone", "address") if not d[k]]
    return out


def ask(payload: Dict, call_cloud) -> Dict:
    request = str(payload.get("request") or "").strip()[:6000]
    if not request:
        raise ValueError("Describe the website first.")
    site_id = str(payload.get("id") or "") or secrets.token_hex(6)
    folder = _dir(site_id)
    pictures = _pictures(site_id)
    extra = ("\n\nPICTURES\n" + "\n".join(pictures) if pictures else "") + ("\n\nTHE PERSON'S STANDING DESIGN RULES. Follow them unless the request says otherwise.\n" + "\n".join("- " + r for r in rules()) if rules() else "")
    if not _versions(folder):
        raw = _model(_new_prompt(), f"REQUEST\n{request}{extra}", _schema(), payload, call_cloud)
        if isinstance(payload.get("style"), dict):  # the person picked a design
            raw["style"] = payload["style"]
        site = clean(raw)
        if not site["name"]:
            site["name"] = "My website"
        if "hero" not in site["order"]:
            site["order"].insert(0, "hero")
        given = request + "\n" + "\n".join(rules())
        _made_up(site, given)
        _made_up_figures(site, given)
        known = payload.get("known") if isinstance(payload.get("known"), dict) else {}  # typed in the form, so never left to the model
        site = clean({**site, "name": known.get("name") or site["name"],
                      "details": {**site["details"], **{k: known[k] for k in ("email", "phone") if known.get(k)}}})
        site = clean(_ground(site, given, known, pictures))
        found = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", request)
        if not site["details"]["email"] and found:
            site["details"]["email"] = found.group()
        v, missing = _save(site_id, site), _missing(site)
        reply = f"Your website for {site['name']} is ready. Tell me what to change." + (f"\n\nStill missing: {', '.join(missing)}." if missing else "") + "\n\nRead every line before you publish. The AI wrote the text and may have assumed something about your business."
        return {**view(site_id, v), "reply": reply, "changed": True}
    site, v, _ = _load(site_id)
    said = [m for m in payload.get("messages") or [] if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    earlier = said[:-1][-4:]
    talk = "EARLIER IN THE CHAT\n" + "\n".join(f"{m['role']}: {m['content'][:600]}" for m in earlier) + "\n\n" if earlier else ""
    given = "\n".join([m["content"] for m in said if m["role"] == "user"][-12:] + [request])
    flat = {**site, "order": ", ".join(site["order"]), "words": {**design.WORDS, **site["words"]},
            "pages": [{**p, "sections": ", ".join(p["sections"])} for p in site["pages"]] + [{**design.PAGE, "sections": ""}]}
    fields = "\n".join(f"{p} = {json.dumps(x, ensure_ascii=False)}" for p, x in flatten(flat))
    if len(fields) > 45000:
        raise ValueError("This website has too much text to change here.")
    got = _model(_edit_prompt(), f"FIELDS\n{fields}{extra}\n\n{talk}REQUEST\n{request}", CHANGES, payload, call_cloud)
    changes = [c for c in got.get("changes") or [] if isinstance(c, dict)] if isinstance(got.get("changes"), list) else []
    new, _ = apply_changes(flat, changes, {})
    new = clean(new, site)
    note = ""
    names = lambda x: [p["menu"].lower() for p in x["pages"]]
    if PAGE_ASK.search(request) and PAGE_NEW.search(request) and len(new["pages"]) <= len(site["pages"]):
        for p in _write_pages(site, request, talk, payload, call_cloud):
            if str(p.get("menu") or "").strip().lower() not in names(new):
                new = clean({**new, "pages": new["pages"] + [p]}, site)
    empty = lambda sec: not any(v if isinstance(v, str) else any(any(i.values()) for i in v) for v in new[sec].values())
    new["order"] = [x for x in new["order"] if x in site["order"] or not empty(x)]  # small models sometimes list every section
    for holder in (new["hero"], new["about"], *new["gallery"]["items"], *new["pages"]):
        if holder["image"] not in pictures:
            holder["image"] = ""
    digits = set(re.findall(r"\d+", given + json.dumps(site, ensure_ascii=False)))
    added = [p for p in new["pages"] if p["menu"].lower() not in names(site)]
    for p in added:
        p["text"] = _no_new_numbers(p["text"], digits)
        fits = next((k for k, words in PAGE_FOR.items() if re.search(words, p["menu"], re.I)), "")
        if fits and fits in new["order"] and not p["sections"]:  # a "Contact" page should hold the contact details
            p["sections"] = [fits]
        if fits and p["sections"] and not any(w in request for w in re.findall(r"\w{7,}", p["text"])):
            p["text"] = ""  # filler next to the real thing
    new = clean(new, site)
    if added:
        listed = " and ".join(f'"{p["menu"]}"' for p in added)
        one = len(added) == 1
        note = (f"I added the page{'' if one else 's'} {listed}. {'It is' if one else 'They are'} in the menu at the top."
                + (" The text is a short draft, so tell me the real details and I will rewrite it." if any(p["text"] for p in added) else "")
                + (" Tell me what it should say." if any(not p["text"] and not p["sections"] for p in added) else ""))
    elif re.match(r"I added the pages?\b", str(got.get("reply") or "")):  # copied from its earlier answer
        note = "I updated " + (" and ".join(f'"{p["menu"]}"' for p, q in zip(new["pages"], site["pages"]) if p != q) or "the website") + "."
    for k in DETAILS:  # a changed contact detail must come from the request
        if new["details"][k] != site["details"][k]:
            probe = {"details": {**dict.fromkeys(DETAILS, ""), k: new["details"][k]}}
            _made_up(probe, given)
            if new["details"][k] and not probe["details"][k]:
                new["details"][k] = site["details"][k]
    _made_up_figures(new, given, site)
    new["words"] = {k: x for k, x in new["words"].items() if x != design.WORDS[k]}
    reply = str(got.get("reply") or "").strip()[:500]
    reply = note or reply
    if new == site:
        reply = reply if not changes and reply else "I couldn't make that change. I can change words, pages, sections, prices, colours, fonts, pictures and the layout of the top."
        return {**view(site_id, v), "reply": reply, "changed": False}
    return {**view(site_id, _save(site_id, new)), "reply": reply or "Done.", "changed": True}
