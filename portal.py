"""Public website for Evolve AI: one fixed page that tells people how to install their own node.

This is the only file that should run on a public host. It has no API, stores nothing and runs no user code.
"""
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Evolve AI</title><meta name="description" content="AI that runs on your computer and remembers what it learns.">
<style>
:root{--bg:#fff;--ink:#1b1c1f;--ink2:#5b5d66;--line:#e4e4e8;--soft:#f1f1f3;--link:#0b63c5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:24px 20px 80px}header{display:flex;justify-content:space-between;font-weight:600;margin-bottom:11vh}
a{color:var(--link)}header a{font-weight:400}h1{font-size:clamp(32px,7vw,48px);line-height:1.1;letter-spacing:-.025em;margin:0 0 16px;text-wrap:balance}
p{margin:0 0 16px;color:var(--ink2);max-width:60ch}h2{font-size:20px;margin:44px 0 8px}
.cmd{display:flex;gap:8px;align-items:center;background:var(--soft);border-radius:12px;padding:8px 8px 8px 16px;margin:20px 0}
code{font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;overflow-x:auto;white-space:pre;flex:1}
button{font:inherit;font-size:14px;font-weight:500;min-height:40px;padding:0 16px;border:0;border-radius:8px;background:var(--ink);color:#fff;cursor:pointer}
:focus-visible{outline:2px solid var(--link);outline-offset:2px}ol{padding-left:22px;color:var(--ink2)}li{margin-bottom:8px}
</style></head><body><main>
<header><span>Evolve AI</span><a href="https://github.com/hochart/project-evolve">GitHub</a></header>
<h1>AI that remembers what it learns</h1>
<p>Evolve AI runs on your own computer. When it fixes a mistake and a test proves the fix, it keeps the lesson and uses it next time, whichever model you choose.</p>
<h2>Install on Mac or Linux</h2>
<p>Open Terminal, paste this line and press Enter.</p>
<div class="cmd"><code id="c">curl -fsSL https://raw.githubusercontent.com/hochart/project-evolve/main/install.sh | bash</code><button id="b">Copy</button></div>
<p>You need Git and Python 3.10 or newer. Evolve then opens in your browser, checks your computer and suggests models that fit it.</p>
<h2>What happens next</h2>
<ol><li>Choose a free model for your computer, or use your own API key.</li><li>Activate your node. Your lessons and tasks are kept on your computer.</li><li>If you want, connect to other nodes and share proven lessons directly.</li></ol>
<h2>On a phone</h2>
<p>A phone can't run a node yet. Install Evolve on a computer first.</p>
</main><script>
document.getElementById('b').onclick=function(){var b=this;navigator.clipboard.writeText(document.getElementById('c').textContent).then(function(){b.textContent='Copied'},function(){b.textContent='Select and copy'})}
</script></body></html>""".encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def do_GET(self):
        path = self.path.split("?")[0]
        code, kind, body = {
            "/": (200, "text/html; charset=utf-8", PAGE),
            "/health": (200, "text/plain", b"ok"),
        }.get(path, (404, "text/plain", b"Not found"))
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Evolve AI public page on port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
