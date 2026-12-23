import argparse
import json
import sqlite3
import subprocess
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def load_active_lessons(db_path: str) -> list[dict]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM lessons WHERE status = 'active' AND proof_bundle IS NOT NULL AND proof_bundle != ''"
        ).fetchall()
        return [dict(r) for r in rows]



def render_dashboard_html(db_path: str) -> str:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, task_id, status, tags, general_rule, times_injected, times_helped, times_failed "
            "FROM lessons ORDER BY status ASC, times_helped DESC, times_injected DESC"
        ).fetchall()

    total = len(rows)
    active = sum(1 for r in rows if r["status"] == "active")
    quarantined = sum(1 for r in rows if r["status"] == "quarantined")
    helped = sum(r["times_helped"] or 0 for r in rows)

    table_rows = ""
    for r in rows:
        badge_color = "#16a34a" if r["status"] == "active" else "#dc2626"
        rule = (r["general_rule"] or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        table_rows += (
            f"<tr>"
            f"<td><code>{r['id'][:10]}</code></td>"
            f"<td>{r['task_id'] or ''}</td>"
            f"<td><span style='background:{badge_color};padding:2px 8px;border-radius:99px;font-size:12px'>{r['status']}</span></td>"
            f"<td>{r['times_injected'] or 0} / {r['times_helped'] or 0} / {r['times_failed'] or 0}</td>"
            f"<td>{rule}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Project Evolve — Node Dashboard</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; }}
  .sub {{ color: #94a3b8; margin-bottom: 20px; font-size: 14px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 20px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px 16px; }}
  .label {{ color: #94a3b8; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
  .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 10px; overflow: hidden; border: 1px solid #334155; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #334155; font-size: 13px; vertical-align: top; }}
  th {{ background: #0b1220; color: #94a3b8; font-weight: 600; }}
  code {{ color: #38bdf8; }}
</style>
</head>
<body>
  <h1>Project Evolve — Node Dashboard</h1>
  <div class="sub">Local DB: <code>{db_path}</code> &middot; API: <code>/lessons</code> &middot; <code>/health</code></div>
  <div class="grid">
    <div class="card"><div class="label">Total Rules</div><div class="val">{total}</div></div>
    <div class="card"><div class="label">Active</div><div class="val" style="color:#4ade80">{active}</div></div>
    <div class="card"><div class="label">Quarantined</div><div class="val" style="color:#f87171">{quarantined}</div></div>
    <div class="card"><div class="label">Total Helps</div><div class="val" style="color:#38bdf8">{helped}</div></div>
  </div>
  <table>
    <thead>
      <tr><th>ID</th><th>Task</th><th>Status</th><th>Inj / Help / Fail</th><th>Rule</th></tr>
    </thead>
    <tbody>{table_rows or '<tr><td colspan="5">No lessons yet.</td></tr>'}</tbody>
  </table>
</body>
</html>"""

def make_handler(db_path: str):
    class LessonHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/" or self.path == "/dashboard":
                html = render_dashboard_html(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            elif self.path == "/lessons":
                payload = json.dumps(load_active_lessons(db_path)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path == "/health":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            print(f"  [NODE] {self.address_string()} - {format % args}")

    return LessonHandler


def serve(db_path: str, host: str, port: int):
    server = HTTPServer((host, port), make_handler(db_path))
    print(f"Project Evolve node serving active verified lessons at http://{host}:{port}/lessons")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down node server.")
        server.server_close()


def pull(peer_url: str, target_db: str):
    url = peer_url.rstrip("/")
    if not url.endswith("/lessons"):
        url += "/lessons"
    print(f"Pulling lessons from {url} ...")
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = resp.read().decode("utf-8")

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    try:
        subprocess.run(
            ["python3", "sync.py", "--input", tmp_path, "--target-db", target_db],
            check=True,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Project Evolve P2P HTTP Node")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_serve = sub.add_parser("serve", help="Serve verified active lessons over HTTP")
    p_serve.add_argument("--db", default="evolve_memory.db")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    p_pull = sub.add_parser("pull", help="Pull & verify lessons from a peer node")
    p_pull.add_argument("--url", required=True, help="Peer base URL, e.g. http://127.0.0.1:8765")
    p_pull.add_argument("--target-db", default="peer_memory.db")

    args = parser.parse_args()
    if args.cmd == "serve":
        serve(args.db, args.host, args.port)
    else:
        pull(args.url, args.target_db)


if __name__ == "__main__":
    main()
