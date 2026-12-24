"""The fixed design behind every website Evolve builds. A site is plain content plus a few style choices; this file draws it."""
import base64
import hashlib
import json
import math
import random
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

FONTS = Path(__file__).resolve().parent / "templates" / "fonts"
# deep: strong background, ink: text on white, tint: pale background, pop: buttons, pop_ink: text on buttons, a and b: artwork
PALETTES = {
    "forest": ("green with pink", "#0c3b2b #10271e #e3efe6 #ff7a90 #3a0713 #2f8a5b #9fce7c"),
    "cobalt": ("blue with coral", "#1433c4 #10183d #e6eafc #ff8f6b #3a1204 #4d6bff #b3c3ff"),
    "plum": ("purple with lime", "#3b1737 #2a1127 #f3e6ee #d8e36b #2b2f05 #8d4377 #e2a0b8"),
    "brick": ("red with yellow", "#8f2216 #3c110b #fbe9e4 #ffd766 #3b2a00 #d4543d #ffb59c"),
    "sea": ("teal with orange", "#0b4a55 #0b2a30 #e0f0f1 #ffb35c #3a2200 #2a8b98 #a5dbd9"),
    "ink": ("black with yellow", "#17181c #17181c #f1f2f4 #ffcf24 #17181c #4a4d57 #c9ccd6"),
    "rose": ("dark pink with pale blue", "#a11d4f #3a0b1e #fde8ef #bfe3ff #0b2b45 #d94a7d #ffb3cb"),
    "slate": ("grey-blue with green", "#23344a #16202d #e8edf3 #7fe0a7 #06301a #4f6d91 #b4c7dd"),
}
FONT_SETS = {
    "elegant": ("high-contrast serif, for hotels, law, beauty, events", "Gloock", "gloock", 400, "Instrument Sans", "instrument", -.02, 1),
    "warm": ("soft serif, for food, craft, family businesses", "Young Serif", "youngserif", 400, "Instrument Sans", "instrument", -.025, 1),
    "modern": ("clean and bold, for software, consulting, clinics", "Schibsted Grotesk", "schibsted", 800, "Schibsted Grotesk", "schibsted", -.04, 1),
    "friendly": ("rounded, for children, pets, community, fitness", "Gabarito", "gabarito", 750, "Gabarito", "gabarito", -.025, 1),
    "strong": ("tall poster letters, for trades, sport, music, streetwear", "Big Shoulders", "bigshoulders", 850, "Instrument Sans", "instrument", -.012, 1.28),
}
ARTS = {"arcs": "quarter circles in a grid", "waves": "flowing bands", "petals": "flower shapes", "blocks": "stacked blocks", "rings": "large rings"}
LAYOUTS = {"split": "words left, picture right", "poster": "very large centred words", "cover": "picture across the full width under the words"}
TONES = {"brand": "strong colour behind the top", "dark": "very dark top", "light": "white top"}
SECTIONS = {
    "hero": {"title": "", "text": "", "button": "", "image": ""},
    "services": {"title": "", "text": "", "items": [{"name": "", "text": ""}]},
    "prices": {"title": "", "text": "", "items": [{"name": "", "text": "", "price": ""}]},
    "about": {"title": "", "text": "", "image": ""},
    "steps": {"title": "", "items": [{"name": "", "text": ""}]},
    "gallery": {"title": "", "items": [{"image": "", "caption": ""}]},
    "faq": {"title": "", "items": [{"question": "", "answer": ""}]},
    "hours": {"title": "", "items": [{"day": "", "open": ""}]},
    "booking": {"title": "", "text": ""},
    "contact": {"title": "", "text": ""},
}
PAGE = {"menu": "", "title": "", "text": "", "image": "", "sections": []}
WORDS = {"home": "Home", "menu": "Menu", "name": "Name", "email": "Email", "day": "Day", "time": "Time", "message": "Message", "send": "Send request",
         "sent": "Your email app should open with the request. Press send there to finish."}
# label, name, palette, font, art, layout, tone, corners, title, text, button
SAMPLES = [
    ("Shop, florist, beauty", "Hana & Co", "rose", "elegant", "arcs", "cover", "brand", "soft", "Flowers for the days that matter", "Weekly bouquets and wedding flowers, cut the same morning.", "Order flowers"),
    ("Clinic, dentist, wellness", "Bright Smile", "sea", "modern", "petals", "split", "light", "soft", "Dentistry without the dread", "Gentle check-ups and same-week repairs, for adults and children.", "Book a check-up"),
    ("Hotel, spa, events", "Lune Hotel", "plum", "elegant", "waves", "cover", "dark", "square", "Twelve rooms above the old harbour", "Stay one night or a month.", "Check dates"),
    ("Gym, sport, trades", "Iron Ox", "ink", "strong", "blocks", "poster", "brand", "square", "Lift heavy. Go home happy.", "A small barbell gym with real coaching.", "Try a class"),
    ("Children, pets, community", "Paws Club", "cobalt", "friendly", "rings", "split", "brand", "soft", "Day care your dog will beg for", "Walks, naps and new friends.", "Book a trial day"),
    ("Consulting, studio, software", "North Studio", "slate", "modern", "arcs", "poster", "light", "square", "Buildings that stay cool", "Architecture for hot cities.", "Talk to us"),
]
_cache = {}


def _font(file: str, name: str, weight: str) -> str:
    if file not in _cache:
        _cache[file] = base64.b64encode((FONTS / f"{file}.woff2").read_bytes()).decode()
    return f'@font-face{{font-family:"{name}";font-weight:{weight};font-display:swap;src:url(data:font/woff2;base64,{_cache[file]}) format("woff2")}}'


def _art(kind: str, seed: str, w: int, h: int) -> str:
    """Original artwork from simple shapes. The site's name picks the arrangement, so two sites rarely look the same."""
    r = random.Random(hashlib.sha256(f"{seed}{kind}".encode()).digest())
    cols, out = ["var(--a)", "var(--b)", "var(--pop)", "var(--mid)"], []
    put = out.append
    if kind == "arcs":
        s = 150
        last = -1
        for y in range(math.ceil(h / s)):
            for x in range(math.ceil(w / s)):
                k = r.choice([i for i in range(5) if i != last])
                last, c, X, Y = k, r.choices(cols, [4, 4, 2, 3])[0], x * s, y * s
                if k == 4:
                    put(f'<circle cx="{X+s/2}" cy="{Y+s/2}" r="{s/2}" fill="{c}"/>')
                    continue
                put(f'<rect x="{X}" y="{Y}" width="{s}" height="{s}" fill="var(--mid)"/>' if r.random() < .3 else "")
                a = [(X, Y, X + s, Y, X, Y + s, 1), (X + s, Y, X + s, Y + s, X, Y, 1), (X + s, Y + s, X, Y + s, X + s, Y, 1), (X, Y + s, X, Y, X + s, Y + s, 1)][k]
                put(f'<path d="M{a[0]} {a[1]}L{a[2]} {a[3]}A{s} {s} 0 0 {a[6]} {a[4]} {a[5]}Z" fill="{c}"/>')
    elif kind == "waves":
        n, base = 7, h * .12
        phase = r.random() * 6
        for i in range(n):
            y, amp = base + i * h / n, h * (.05 + .05 * r.random())
            pts = [(x, y + amp * math.sin(x / w * 5 + phase + i * .55)) for x in range(0, w + 61, 60)]
            put(f'<path d="M0 {h}L' + "L".join(f"{x} {v:.0f}" for x, v in pts) + f'L{w} {h}Z" fill="{["var(--mid)", "var(--a)", "var(--b)", "var(--pop)", "var(--a)", "var(--mid)", "var(--b)"][i]}"/>')
    elif kind == "petals":
        spots = []
        for _ in range(400):
            size = r.choice([70, 95, 130, 175])
            x, y = r.uniform(0, w), r.uniform(0, h)
            if all(math.hypot(x - a, y - b) > (size + c) * .98 for a, b, c in spots):
                spots.append((x, y, size))
        for x, y, size in spots:
            n, c, core = r.choice([5, 6, 8]), r.choice(cols[:3]), r.choice(["var(--deep)", "var(--mid)"])
            turn = r.uniform(0, 60)
            petal = f'<ellipse cx="0" cy="{-size*.55:.0f}" rx="{size*(1.5/n+.06):.0f}" ry="{size*.43:.0f}"/>'
            put(f'<g transform="translate({x:.0f} {y:.0f}) rotate({turn:.0f})" fill="{c}">' + "".join(f'<g transform="rotate({i*360/n:.0f})">{petal}</g>' for i in range(n)) + f'<circle r="{size*.2:.0f}" fill="{core}"/></g>')
    elif kind == "blocks":
        x = 0
        while x < w:
            bw = r.choice([60, 90, 120, 150])
            y = r.uniform(0, h * .45)
            while y < h:
                bh = r.choice([60, 110, 170, 260])
                put(f'<rect x="{x}" y="{y:.0f}" width="{bw}" height="{bh}" fill="{r.choices(cols, [4, 4, 1, 4])[0]}"/>')
                y += bh
            x += bw
    else:
        for i in range(3):
            x, y, big = w * (.18 + .34 * i + r.uniform(-.06, .06)), h * r.uniform(.25, .8), r.uniform(.3, .52) * max(h, 420)
            for j in range(5):
                put(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{big*(1-j*.19):.0f}" fill="{cols[(i+j) % 4]}"/>')
    return f'<svg class="art" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">{"".join(out)}</svg>'


CSS = """*{box-sizing:border-box;margin:0}html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{font:400 18px/1.6 var(--body),system-ui,sans-serif;color:var(--ink);background:#fff;-webkit-font-smoothing:antialiased;overflow-wrap:break-word}
h1,h2,.big{font-family:var(--head),Georgia,serif;font-weight:var(--hw);letter-spacing:var(--ls);line-height:1;text-wrap:balance}
h2{font-size:calc(clamp(38px,5vw,68px)*var(--hs))}h3{font-size:22px;line-height:1.3;font-weight:650}p{text-wrap:pretty;white-space:pre-line}a{color:inherit;text-underline-offset:4px}
img,.art{display:block;width:100%;height:100%;object-fit:cover}button,input,textarea{font:inherit;color:inherit}:focus-visible{outline:3px solid var(--pop);outline-offset:3px}
.w{width:min(1180px,100% - 48px);margin-inline:auto}.soft{color:color-mix(in srgb,var(--ink),#fff 28%)}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:54px;padding:0 26px;border:0;border-radius:var(--rad);background:var(--pop);color:var(--pop-ink);font-weight:650;text-decoration:none;cursor:pointer;transition:filter .15s}.btn:hover{filter:brightness(1.08)}
.hero{--mid:color-mix(in srgb,var(--deep),#fff 12%);background:var(--deep);color:#fff;display:flex;flex-direction:column;min-height:min(92svh,900px)}
.hero.dark{--deep:color-mix(in srgb,var(--deep0),#000 58%)}.hero.light{background:#fff;color:var(--ink);--mid:var(--tint)}
.top{display:flex;align-items:center;gap:28px;padding-block:22px}.top .n{margin-right:auto;font-size:21px;font-weight:700;text-decoration:none}.top nav{display:flex;gap:26px}.top nav a{text-decoration:none}.top nav a:hover,.top [aria-current]{text-decoration:underline}.mn{display:none;position:relative;border:0;padding:0}.mn summary{font-size:17px;border:1.5px solid;border-radius:var(--rad);min-height:46px;padding:0 16px;align-items:center}.mn summary:after{display:none}.mn div{position:absolute;right:0;top:54px;z-index:9;background:#fff;color:var(--ink);border-radius:var(--rad);padding:8px 0;min-width:220px;box-shadow:0 16px 50px -12px #0009;display:grid}.mn a{padding:12px 20px;text-decoration:none}.hero.sub{min-height:0;overflow:visible}.sub h1{font-size:calc(clamp(44px,7vw,104px)*var(--hs));padding-block:clamp(36px,6vw,80px) clamp(30px,4vw,52px)}.sub .pic{height:clamp(70px,11vw,150px)}.txt{font-size:clamp(19px,1.7vw,23px);line-height:1.65;max-width:34em}.story.has .w{display:grid;grid-template-columns:1fr 1fr;gap:clamp(30px,6vw,90px);align-items:start}.story img{border-radius:var(--rad);height:auto}[hidden]{display:none!important}.top .btn{min-height:46px;padding:0 20px}
.hero p{font-size:clamp(19px,1.7vw,23px);line-height:1.5;max-width:34em}.hero .btn{margin-top:32px}.hero .top .btn{margin-top:0}.pic{overflow:hidden}
.split .in{flex:1;display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr)}.split .t{align-self:center;padding:50px clamp(28px,5vw,80px) 70px max(24px,calc((100vw - 1180px)/2))}.split h1{font-size:calc(clamp(44px,5.6vw,88px)*var(--hs));margin-bottom:24px}.split .pic{min-height:420px;position:relative;background:var(--mid)}.split .pic>*{position:absolute;inset:0}
.poster .in{flex:1;position:relative;display:grid;place-items:center;text-align:center;padding:40px 24px 90px;isolation:isolate}.poster .t{max-width:1100px}.poster h1{font-size:calc(clamp(52px,10vw,164px)*var(--hs));line-height:.94;margin-bottom:28px}.poster p{margin-inline:auto}.poster .pic{height:clamp(110px,17vw,230px)}
.cover .t{padding-block:clamp(40px,7vw,100px) clamp(36px,4vw,64px);display:grid;grid-template-columns:minmax(0,7fr) minmax(0,4fr);gap:24px 60px;align-items:end}.cover h1{font-size:calc(clamp(46px,7.4vw,118px)*var(--hs));line-height:.95}.cover .pic{flex:1;min-height:clamp(260px,38vh,460px);position:relative}.cover .pic>*{position:absolute;inset:0}
.s{padding-block:clamp(76px,10vw,150px)}.s+.s.white{padding-top:0}.tint{background:var(--tint)}.tint+.s.white,.deep+.s.white{padding-top:clamp(76px,10vw,150px)}.tint+.tint{background:#fff;padding-top:clamp(76px,10vw,150px)}.deep{background:var(--deep0);color:#fff}
.lead{margin-top:20px;max-width:38em}.two{display:grid;grid-template-columns:minmax(0,4fr) minmax(0,7fr);gap:clamp(30px,6vw,96px)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 clamp(28px,5vw,80px);margin-top:clamp(30px,4vw,56px)}.grid>div{border-top:2px solid var(--ink);padding:20px 0 40px}.grid h3{font-size:clamp(23px,2.2vw,30px);margin-bottom:8px}
.row{display:grid;grid-template-columns:1fr auto;gap:2px 28px;padding:22px 0;border-top:1px solid color-mix(in srgb,var(--ink),#fff 78%)}.row p{grid-column:1}.row b{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}.row h3{font-size:clamp(21px,2vw,27px)}
.about .big{font-size:calc(clamp(34px,4.6vw,66px)*var(--hs));line-height:1.06}.about.has .w{display:grid;grid-template-columns:1fr 1fr;gap:clamp(30px,6vw,90px);align-items:center}.about img{border-radius:var(--rad);max-height:640px}.about .lead{font-size:20px}
ol.st{list-style:none;padding:0;counter-reset:n;display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:34px;margin-top:50px}ol.st li{counter-increment:n}ol.st li:before{content:counter(n);display:block;font:var(--hw) 64px/1 var(--head);color:var(--a);margin-bottom:14px}ol.st h3{margin-bottom:6px}
.gal{columns:3 280px;column-gap:16px;margin-top:40px}.gal figure{break-inside:avoid;margin:0 0 16px}.gal img{border-radius:var(--rad);height:auto}.gal figcaption{font-size:16px;margin-top:8px}
details{border-top:1px solid color-mix(in srgb,var(--ink),#fff 78%);padding:20px 0}summary{cursor:pointer;font-size:21px;font-weight:650;list-style:none;display:flex;justify-content:space-between;gap:20px}summary::-webkit-details-marker{display:none}summary:after{content:"+";font-weight:400;font-size:28px;line-height:1}details[open] summary:after{content:"\\2212"}details p{margin-top:12px;max-width:40em}
form{display:grid;grid-template-columns:1fr 1fr;gap:18px}label{display:grid;gap:7px;font-weight:600}.full{grid-column:1/-1}input,textarea{min-height:54px;width:100%;border:0;border-radius:var(--rad);padding:12px 14px;background:#fff;color:var(--ink)}
.reach{display:grid;gap:10px;font-size:clamp(20px,2.2vw,28px);line-height:1.4;justify-items:start}footer{background:color-mix(in srgb,var(--deep0),#000 45%);color:#fff;padding:28px 0;font-size:16px}
@media(max-width:800px){.w{width:calc(100% - 36px)}.top nav{display:none}.mn{display:block}.top{gap:12px}.top .btn{padding:0 15px;font-size:16px}.top .n{font-size:19px;min-width:0}.split .in,.two,.grid,.cover .t,.about.has .w,.story.has .w{grid-template-columns:minmax(0,1fr)}.split .t{padding:40px 18px 48px}.hero{min-height:88svh}.poster .pic{height:150px}form{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
SCRIPT = """document.addEventListener('click',function(e){var a=e.target.closest('a');document.querySelectorAll('.mn[open]').forEach(function(d){if(a||!d.contains(e.target))d.open=false});if(!a||!('page' in a.dataset))return;var all=document.querySelectorAll('[data-is]');if(!all.length)return;e.preventDefault();all.forEach(function(p){p.hidden=p.dataset.is!==a.dataset.page});var id=a.getAttribute('href').slice(1),to=id!=='top'&&document.getElementById(id);if(to)to.scrollIntoView();else scrollTo(0,0)});
document.querySelectorAll('form').forEach(function(f){f.onsubmit=function(e){e.preventDefault();var t='';f.querySelectorAll('label').forEach(function(l){var i=l.querySelector('input,textarea');if(i.value)t+=l.firstChild.data.trim()+': '+i.value+'\\n'});location.href='mailto:'+f.dataset.to+'?subject='+encodeURIComponent(f.dataset.subject)+'&body='+encodeURIComponent(t);f.querySelector('[role=status]').textContent=f.dataset.sent}})"""


def slugs(site: dict) -> list:
    """One file name for each extra page."""
    out = []
    for n, p in enumerate(site["pages"], 1):
        plain = unicodedata.normalize("NFKD", p["menu"]).encode("ascii", "ignore").decode().lower()
        base = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:40] or f"page-{n}"
        base = f"{base}-page" if base == "index" else base
        out.append(base if base not in out else f"{base}-{n}")
    return out


def render(site: dict, image) -> str:
    """The whole website in one document, for the preview. image(name) returns the address of a picture, or ''."""
    return _draw(site, image, False)[""]


def render_files(site: dict, image) -> dict:
    """One file per page, for putting online: {"index.html": ..., "our-story.html": ...}"""
    return {(f"{k}.html" if k else "index.html"): v for k, v in _draw(site, image, True).items()}


def _draw(site: dict, image, files: bool) -> dict:
    e = lambda v: escape(str(v or "").strip())
    st, contact, words = site["style"], site["details"], {**WORDS, **{k: v for k, v in site["words"].items() if v}}
    deep, ink, tint, pop, pop_ink, a, b = PALETTES[st["palette"]][1].split()
    _, head, hfile, hw, body, bfile, ls, hs = FONT_SETS[st["font"]]
    fonts = [_font(hfile, head, "400 900" if hw != 400 else "400")] + ([_font(bfile, body, "400 700")] if bfile != hfile else [])
    items = lambda s, *keys: [i for i in site[s]["items"] if any(str(i.get(k) or "").strip() for k in keys)]
    names = slugs(site)
    page_of = {s: n for n, p in zip(names, site["pages"]) for s in p["sections"]}
    show = []
    for s in list(dict.fromkeys([*site["order"], *page_of])):
        need = {"services": ("name",), "prices": ("name",), "steps": ("name",), "faq": ("question",), "hours": ("day",)}.get(s)
        if (need and not items(s, *need)) or (s == "gallery" and not any(image(i["image"]) for i in site[s]["items"])):
            continue
        if s == "about" and not (site[s]["title"] or site[s]["text"]):
            continue
        show.append(s)
    email, phone, address = (contact[k].strip() for k in ("email", "phone", "address"))
    if (email or phone or address) and "contact" not in show:
        show.append("contact")

    def link(here: str, page: str, anchor: str = "") -> str:
        """The attributes of a link to a page, or to a section on it."""
        if files:
            path = "" if page == here else f"{page}.html" if page else "index.html"
            return f'href="{path}{"#" + anchor if anchor else ""}"' if path or anchor else 'href="#top"'
        return f'href="#{anchor or "top"}" data-page="{page}"'

    def goal(here: str) -> str:
        s = "booking" if "booking" in show else "contact" if "contact" in show else ""
        return link(here, page_of.get(s, ""), s)

    def nav(here: str) -> str:
        section = [(x, "") for x in show if x not in ("hero", "booking") and x not in page_of and 0 < len(site[x]["title"].strip()) <= 22]
        links = [f'<a {link(here, "", x)}>{e(site[x]["title"])}</a>' for x, _ in section[:max(0, 6 - len(names))]]
        links += [f'<a {link(here, n)}{" aria-current=page" if n == here else ""}>{e(p["menu"])}</a>' for n, p in zip(names, site["pages"])]
        if names:
            links.insert(0, f'<a {link(here, "")}{" aria-current=page" if not here else ""}>{e(words["home"])}</a>')
        label = e(site["hero"]["button"])
        btn = f'<a class="btn" {goal(here)}>{label}</a>' if label else ""
        small = f'<details class="mn"><summary>{e(words["menu"])}</summary><div>{"".join(links)}</div></details>' if links else ""
        return f'<header class="top w"><a class="n" {link(here, "")}>{e(site["name"])}</a><nav>{"".join(links)}</nav>{btn}{small}</header>'
    title = lambda s: f'<h2>{e(site[s]["title"])}</h2>' if site[s]["title"].strip() else ""
    para = lambda t, c="lead soft": f'<p class="{c}">{e(t)}</p>' if str(t).strip() else ""

    def section(s: str) -> str:
        c, out = site[s], []
        if s == "hero":
            pic = image(c["image"])
            wide = st["layout"] != "split"
            art = f'<img src="{escape(pic)}" alt="">' if pic else _art(st["art"], site["name"], 1650 if wide else 750, 450 if wide else 900)
            label = e(c["button"])
            btn = f'<a class="btn" {goal("")}>{label}</a>' if label else ""
            h1, text = f'<h1>{e(c["title"] or site["name"])}</h1>', para(c["text"], "")
            inner = {"split": f'{nav("")}<div class="in"><div class="t">{h1}{text}{btn}</div><div class="pic">{art}</div></div>',
                     "poster": f'{nav("")}<div class="in"><div class="t">{h1}{text}{btn}</div></div><div class="pic">{art}</div>',
                     "cover": f'{nav("")}<div class="t w">{h1}<div>{text}{btn}</div></div><div class="pic">{art}</div>'}[st["layout"]]
            out.append(f'<div class="hero {st["layout"]} {st["tone"]}" id="top">{inner}</div>')
        elif s == "services":
            out.append(f'<section class="s white" id="{s}"><div class="w">{title(s)}{para(c["text"])}<div class="grid">' + "".join(f'<div><h3>{e(i["name"])}</h3>{para(i["text"], "soft")}</div>' for i in items(s, "name")) + "</div></div></section>")
        elif s in ("prices", "hours"):
            rows = "".join(f'<div class="row"><h3>{e(i["name"])}</h3><b>{e(i["price"])}</b>{para(i["text"], "soft")}</div>' for i in items(s, "name")) if s == "prices" else "".join(f'<div class="row"><h3>{e(i["day"])}</h3><b>{e(i["open"])}</b></div>' for i in items(s, "day"))
            out.append(f'<section class="s white" id="{s}"><div class="w two"><div>{title(s)}{para(c.get("text", ""))}</div><div>{rows}</div></div></section>')
        elif s == "about":
            pic = image(c["image"])
            out.append(f'<section class="s tint about{" has" if pic else ""}" id="{s}"><div class="w"><div><h2 class="big">{e(c["title"])}</h2>{para(c["text"], "lead")}</div>' + (f'<img src="{escape(pic)}" alt="">' if pic else "") + "</div></section>")
        elif s == "steps":
            out.append(f'<section class="s white" id="{s}"><div class="w">{title(s)}<ol class="st">' + "".join(f'<li><h3>{e(i["name"])}</h3>{para(i["text"], "soft")}</li>' for i in items(s, "name")) + "</ol></div></section>")
        elif s == "gallery":
            out.append(f'<section class="s white" id="{s}"><div class="w">{title(s)}<div class="gal">' + "".join(f'<figure><img src="{escape(image(i["image"]))}" alt="{e(i["caption"])}" loading="lazy">' + (f'<figcaption>{e(i["caption"])}</figcaption>' if i["caption"].strip() else "") + "</figure>" for i in c["items"] if image(i["image"])) + "</div></div></section>")
        elif s == "faq":
            out.append(f'<section class="s white" id="{s}"><div class="w two"><div>{title(s)}</div><div>' + "".join(f'<details><summary>{e(i["question"])}</summary>{para(i["answer"], "soft")}</details>' for i in items(s, "question")) + "</div></div></section>")
        elif s == "booking":
            f = lambda k, kind, cls="": f'<label class="{cls}">{e(words[k])} <input type="{kind}" required></label>'
            form = (f'<form data-to="{e(email)}" data-subject="{e(site["name"])}" data-sent="{e(words["sent"])}">{f("name", "text")}{f("email", "email")}{f("day", "date")}{f("time", "time")}'
                    f'<label class="full">{e(words["message"])} <textarea rows="3"></textarea></label><button class="btn full">{e(words["send"])}</button><p class="full" role="status"></p></form>') if email else (f'<a class="btn" href="tel:{e(phone)}">{e(phone)}</a>' if phone else "")
            out.append(f'<section class="s deep" id="{s}"><div class="w two"><div>{title(s)}{para(c["text"], "lead")}</div><div>{form}</div></div></section>')
        elif s == "contact":
            links = [f'<a href="mailto:{e(email)}">{e(email)}</a>' if email else "", f'<a href="tel:{e(phone)}">{e(phone)}</a>' if phone else "",
                     f'<a href="https://www.google.com/maps/search/?api=1&amp;query={quote(address)}" target="_blank" rel="noopener">{e(address)}</a>' if address else ""]
            out.append(f'<section class="s tint" id="{s}"><div class="w two"><div>{title(s)}{para(c["text"], "lead")}</div><div class="reach">{"".join(links)}</div></div></section>')
        return "".join(out)

    def home() -> str:
        first = section("hero") if "hero" in show else f'<div class="hero sub {st["tone"]}" id="top">{nav("")}</div>'
        return first + "<main>" + "".join(section(s) for s in show if s != "hero" and s not in page_of) + "</main>"

    def page(name: str, p: dict) -> str:
        pic = image(p["image"])
        words_in = f'<section class="s white story{" has" if pic else ""}"><div class="w">{para(p["text"], "txt")}' + (f'<img src="{escape(pic)}" alt="">' if pic else "") + "</div></section>" if p["text"].strip() or pic else ""
        top = f'<div class="hero sub {st["tone"]}">{nav(name)}<div class="w"><h1>{e(p["title"] or p["menu"])}</h1></div><div class="pic">{_art(st["art"], site["name"] + name, 1650, 300)}</div></div>'
        return top + "<main>" + words_in + "".join(section(s) for s in show if page_of.get(s) == name) + "</main>"

    root = f':root{{--deep0:{deep};--deep:{deep};--ink:{ink};--tint:{tint};--pop:{pop};--pop-ink:{pop_ink};--a:{a};--b:{b};--mid:{tint};--head:"{head}";--body:"{body}";--hw:{hw};--ls:{ls}em;--hs:{hs};--rad:{"0" if st["corners"] == "square" else "10px"}}}'
    foot = f'<footer><div class="w">{e(site["name"])}</div></footer>'

    def doc(title: str, about: str, body: str) -> str:
        return (f'<!doctype html>\n<html lang="{e(site["lang"]) or "en"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>'
                f'<meta name="description" content="{e(about)[:300]}"><style>{"".join(fonts)}{root}{CSS}</style></head><body>{body}{foot}<script>{SCRIPT}</script></body></html>')
    if files:
        out = {"": doc(site["name"], site["hero"]["text"], home())}
        for n, p in zip(names, site["pages"]):
            out[n] = doc(f'{p["title"] or p["menu"]}, {site["name"]}', p["text"], page(n, p))
        return out
    body = f'<div data-is="">{home()}</div>' + "".join(f'<div data-is="{n}" hidden>{page(n, p)}</div>' for n, p in zip(names, site["pages"])) if names else home()
    return {"": doc(site["name"], site["hero"]["text"], body)}
