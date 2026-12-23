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
  h2 {{ margin: 0 0 12px; font-size: 16px; color: #f8fafc; }}
  .sub {{ color: #94a3b8; margin-bottom: 20px; font-size: 14px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 20px; }}
  .two-col {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; margin-bottom: 20px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }}
  .label {{ color: #94a3b8; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
  .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
  input, textarea {{ width: 100%; box-sizing: border-box; background: #0f172a; color: #e2e8f0; border: 1px solid #334155; border-radius: 8px; padding: 9px 10px; font-family: inherit; font-size: 13px; margin-bottom: 10px; }}
  textarea {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; min-height: 90px; resize: vertical; }}
  button {{ background: #2563eb; color: white; border: none; border-radius: 8px; padding: 9px 14px; font-weight: 600; font-size: 13px; cursor: pointer; }}
  button:hover {{ background: #1d4ed8; }}
  button:disabled {{ background: #475569; cursor: not-allowed; }}
  pre {{ background: #0b1220; border: 1px solid #334155; border-radius: 8px; padding: 10px; font-size: 12px; overflow-x: auto; white-space: pre-wrap; margin: 10px 0 0; color: #cbd5e1; display: none; }}
  table {{ width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 10px; overflow: hidden; border: 1px solid #334155; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #334155; font-size: 13px; vertical-align: top; }}
  th {{ background: #0b1220; color: #94a3b8; font-weight: 600; }}
  code {{ color: #38bdf8; }}
  .row-inline {{ display: flex; gap: 8px; }}
  .row-inline input {{ margin-bottom: 0; flex: 1; }}
  label.small {{ display: flex; align-items: center; gap: 6px; font-size: 12px; color: #cbd5e1; margin-bottom: 10px; }}
  label.small input {{ width: auto; margin: 0; }}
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

  <div class="two-col">
    <div class="card">
      <h2>Pull &amp; Verify from Peer Node</h2>
      <div class="row-inline">
        <input id="peerUrl" type="text" placeholder="http://127.0.0.1:8765" value="http://127.0.0.1:8765" />
        <button id="pullBtn" onclick="pullPeer()">Pull &amp; Verify</button>
      </div>
      <pre id="pullOut"></pre>
    </div>

    <div class="card">
      <h2>Run Task (Dual-Track)</h2>
      <input id="taskPrompt" type="text" placeholder="Prompt: Write to_slug(text: str) -> str ..." />
      <input id="taskTags" type="text" value="parsing,validation" placeholder="Tags (comma-separated)" />
      <textarea id="taskTest" placeholder="from solution import ...

def test_example():
    assert ..."></textarea>
      <label class="small"><input id="taskLearn" type="checkbox" /> Invoke Meta-Critic (--learn) if all local attempts fail</label>
      <button id="runBtn" onclick="runTask()">Run Task</button>
      <pre id="runOut"></pre>
    </div>
  </div>

  <table>
    <thead>
      <tr><th>ID</th><th>Task</th><th>Status</th><th>Inj / Help / Fail</th><th>Rule</th></tr>
    </thead>
    <tbody>{table_rows or '<tr><td colspan="5">No lessons yet.</td></tr>'}</tbody>
  </table>

<script>
async function pullPeer() {{
  const btn = document.getElementById('pullBtn');
  const out = document.getElementById('pullOut');
  btn.disabled = true;
  out.style.display = 'block';
  out.textContent = 'Pulling and verifying proof bundles...';
  try {{
    const res = await fetch('/api/pull', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ url: document.getElementById('peerUrl').value.trim() }})
    }});
    const data = await res.json();
    out.textContent = data.output || data.error || 'Done.';
  }} catch (err) {{
    out.textContent = 'Error: ' + err;
  }} finally {{
    btn.disabled = false;
  }}
}}

async function runTask() {{
  const btn = document.getElementById('runBtn');
  const out = document.getElementById('runOut');
  btn.disabled = true;
  out.style.display = 'block';
  out.textContent = 'Running Dual-Track loop via evolve_cli.py...';
  try {{
    const res = await fetch('/api/run', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{
        prompt: document.getElementById('taskPrompt').value.trim(),
        tags: document.getElementById('taskTags').value.trim(),
        test_code: document.getElementById('taskTest').value,
        learn: document.getElementById('taskLearn').checked
      }})
    }});
    const data = await res.json();
    let msg = data.output || data.error || 'Done.';
    if (data.solution) {{
      msg += '\n\n--- Verified solution.py ---\n' + data.solution;
    }}
    out.textContent = msg;
  }} catch (err) {{
    out.textContent = 'Error: ' + err;
  }} finally {{
    btn.disabled = false;
  }}
}}
</script>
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

        def _send_json(self, code: int, obj: dict):
            payload = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            try:
                body = json.loads(raw)
            except Exception as e:
                self._send_json(400, {"error": f"Invalid JSON: {e}"})
                return

            if self.path == "/api/pull":
                peer_url = (body.get("url") or "").strip().rstrip("/")
                if not peer_url:
                    self._send_json(400, {"error": "Missing peer URL"})
                    return
                if not peer_url.endswith("/lessons"):
                    peer_url += "/lessons"
                try:
                    with urllib.request.urlopen(peer_url, timeout=10) as resp:
                        data = resp.read().decode("utf-8")
                    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
                        tmp.write(data)
                        tmp_path = tmp.name
                    try:
                        proc = subprocess.run(
                            ["python3", "sync.py", "--input", tmp_path, "--target-db", db_path],
                            capture_output=True, text=True, timeout=60,
                        )
                        out = (proc.stdout + "\n" + proc.stderr).strip()
                        self._send_json(200 if proc.returncode == 0 else 500, {"output": out})
                    finally:
                        Path(tmp_path).unlink(missing_ok=True)
                except Exception as e:
                    self._send_json(500, {"error": str(e)})
                return

            if self.path == "/api/run":
                prompt = (body.get("prompt") or "").strip()
                test_code = body.get("test_code") or ""
                tags = (body.get("tags") or "parsing,validation").strip()
                learn = bool(body.get("learn"))
                if not prompt or not test_code.strip():
                    self._send_json(400, {"error": "Both prompt and test_code are required."})
                    return
                with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
                    tf.write(test_code)
                    test_path = tf.name
                with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as sf:
                    out_path = sf.name
                try:
                    cmd = [
                        "python3", "evolve_cli.py",
                        "--prompt", prompt,
                        "--test", test_path,
                        "--out", out_path,
                        "--tags", tags,
                        "--db", db_path,
                    ]
                    if learn:
                        cmd.append("--learn")
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                    sol = Path(out_path).read_text(encoding="utf-8").strip() if Path(out_path).exists() else ""
                    out = (proc.stdout + "\n" + proc.stderr).strip()
                    self._send_json(200, {"output": out, "solution": sol})
                except Exception as e:
                    self._send_json(500, {"error": str(e)})
                finally:
                    Path(test_path).unlink(missing_ok=True)
                    Path(out_path).unlink(missing_ok=True)
                return

            self._send_json(404, {"error": "Not found"})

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
