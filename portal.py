"""Public website for Evolve AI: what it is, sign-up, and how to install it.

This is the only server that should run on a public host. It sends fixed files, stores nothing and runs no user code.
Accounts live in Supabase, and the browser talks to Supabase directly. Set these on the host:
  SUPABASE_URL               https://<project>.supabase.co
  SUPABASE_PUBLISHABLE_KEY   the public key (sb_publishable_... or the older anon key), never a secret key
"""
import base64
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"


def config() -> dict:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    if not url and not key:
        return {}
    if not re.fullmatch(r"https://[a-z0-9.-]+|http://(127\.0\.0\.1|localhost):\d+", url):
        raise SystemExit("SUPABASE_URL should look like https://abcd1234.supabase.co")
    role = ""
    if key.startswith("eyJ"):
        try:
            part = key.split(".")[1]
            role = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))).get("role", "")
        except (IndexError, ValueError):
            role = "unreadable"
    if not (key.startswith("sb_publishable_") or role == "anon"):
        raise SystemExit("SUPABASE_PUBLISHABLE_KEY must be the public key. A secret key here would be visible to everyone.")
    return {"url": url, "key": key}


def pages(cfg: dict) -> dict:
    html, js = "text/html; charset=utf-8", "text/javascript; charset=utf-8"
    files = {
        "/": ("index.html", html), "/account": ("account.html", html), "/install": ("install.html", html), "/site.css": ("site.css", "text/css; charset=utf-8"),
        "/site.js": ("site.js", js), "/cmd.js": ("cmd.js", js), "/tour.js": ("tour.js", js), "/why.js": ("why.js", js), "/install.js": ("install.js", js), "/account.js": ("account.js", js), "/supabase.js": ("supabase.js", js),
        "/icon.png": ("icon.png", "image/png"),
    }
    out = {p: ((SITE / f).read_bytes(), kind) for p, (f, kind) in files.items()}
    out["/config.js"] = (f"window.EVOLVE={json.dumps(cfg)};".encode("utf-8"), js)
    out["/install.sh"] = ((SITE.parent / "install.sh").read_bytes(), "text/plain; charset=utf-8")
    out["/health"] = (b"ok", "text/plain")
    return out


def make_handler(cfg: dict):
    served = pages(cfg)
    policy = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
              f"connect-src {cfg.get('url', chr(39) + 'none' + chr(39))}; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def do_GET(self):
            path = self.path.split("?")[0]
            body, kind = served.get(path if path == "/" else path.rstrip("/"), (b"Not found", "text/plain"))
            self.send_response(200 if body != b"Not found" else 404)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=86400" if kind.startswith(("font", "image")) else "no-cache")
            self.send_header("Content-Security-Policy", policy)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Strict-Transport-Security", "max-age=31536000")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        do_HEAD = do_GET

        def log_message(self, *args):
            pass  # keep no record of visitors

    return Handler


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    settings = config()
    print(f"Evolve AI website on port {port}. Accounts: {'on' if settings else 'off, Supabase is not set'}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), make_handler(settings)).serve_forever()
