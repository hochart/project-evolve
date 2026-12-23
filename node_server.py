
PWA_MANIFEST = """{
  "name": "Evolve AI",
  "short_name": "Evolve AI",
  "start_url": "/divisions",
  "display": "standalone",
  "background_color": "#0f172a",
  "theme_color": "#0f172a",
  "icons": [
    {
      "src": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 192 192'%3E%3Crect width='192' height='192' rx='36' fill='%230ea5e9'/%3E%3Ctext x='96' y='128' font-family='sans-serif' font-size='96' font-weight='bold' text-anchor='middle' fill='%23ffffff'%3EE%3C/text%3E%3C/svg%3E",
      "sizes": "192x192",
      "type": "image/svg+xml"
    }
  ]
}"""

PWA_SW = """self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => self.clients.claim());
self.addEventListener('fetch', e => {});"""

PWA_HEAD = '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0f172a"><link rel="manifest" href="/manifest.json"><script>if("serviceWorker" in navigator){navigator.serviceWorker.register("/sw.js").catch(()=>{});}</script>'


def _load_divisions_snapshot():
    import sqlite3, json
    from pathlib import Path
    base = Path(__file__).parent
    snap = {
        "div1_router": {"arms": 0, "total_runs": 0, "top_arm": None},
        "div2_repo": {"status": "no_run", "changed_files": []},
        "div3_memory": {"trusted": 0, "probationary": 0, "demoted": 0, "lessons": []},
        "div4_verifier": {"badge": "UNVERIFIED", "ood_passed": None, "diff_sha256": None},
        "div5_efficiency": {"tier": "unknown", "ram_gb": 0, "models": [], "arms": []},
    }
    try:
        from router import ARMS
        snap["div1_router"]["arms"] = len(ARMS)
    except Exception:
        pass
    rdb = base / "routing_log.db"
    if rdb.exists():
        with sqlite3.connect(rdb) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT arm_id, COUNT(*) AS runs,
                       ROUND(AVG(passed) * 100, 1) AS pass_rate_pct,
                       ROUND(AVG(latency_sec), 2) AS avg_latency_sec,
                       ROUND(AVG(tokens_used), 0) AS avg_tokens,
                       ROUND(AVG(passed) / MAX(AVG(latency_sec), 0.1), 3) AS pass_per_sec
                FROM routing_log GROUP BY arm_id ORDER BY pass_per_sec DESC
            """).fetchall()
            arms = [dict(r) for r in rows]
            snap["div5_efficiency"]["arms"] = arms
            snap["div1_router"]["total_runs"] = sum(a["runs"] for a in arms)
            if arms:
                snap["div1_router"]["top_arm"] = arms[0]["arm_id"]
    rep = base / "verification_report.json"
    if rep.exists():
        try:
            d = json.loads(rep.read_text(encoding="utf-8"))
            snap["div2_repo"] = {"status": d.get("status"), "changed_files": d.get("changed_files", [])}
            sv = d.get("scientific_verification") or {}
            snap["div4_verifier"] = {
                "badge": sv.get("badge", d.get("status", "UNVERIFIED")),
                "ood_passed": (sv.get("ood_check") or {}).get("passed"),
                "diff_sha256": sv.get("diff_sha256"),
            }
        except Exception:
            pass
    mdb = base / "memory_trust.db"
    if mdb.exists():
        with sqlite3.connect(mdb) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT lesson_id, status, trust_score, times_helped, times_applied, regression_passed, general_rule FROM lesson_trust ORDER BY trust_score DESC").fetchall()
            lessons = [dict(r) for r in rows]
            snap["div3_memory"]["lessons"] = lessons
            for l in lessons:
                k = l.get("status", "probationary")
                if k in snap["div3_memory"]:
                    snap["div3_memory"][k] += 1
    npf = base / "node_profile.json"
    if npf.exists():
        try:
            d = json.loads(npf.read_text(encoding="utf-8"))
            rec = d.get("node_recommendation") or {}
            snap["div5_efficiency"]["tier"] = rec.get("tier", "unknown")
            snap["div5_efficiency"]["ram_gb"] = d.get("ram_gb", 0)
            snap["div5_efficiency"]["models"] = d.get("installed_ollama_models", [])
        except Exception:
            pass
    return snap

DIVISIONS_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Evolution AI — 5 Divisions</title>
<style>
body{font-family:-apple-system,system-ui,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:24px;}
h1{margin:0 0 6px;font-size:24px;} .sub{color:#94a3b8;margin-bottom:20px;}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-bottom:24px;}
.card{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:16px;}
.card h3{margin:0 0 8px;font-size:14px;color:#38bdf8;text-transform:uppercase;letter-spacing:.04em;}
.big{font-size:18px;font-weight:700;margin-bottom:4px;overflow-wrap:anywhere;word-break:break-word;line-height:1.25;} .muted{color:#94a3b8;font-size:13px;}
table{width:100%;border-collapse:collapse;background:#1e293b;border-radius:10px;overflow:hidden;margin-bottom:20px;}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #334155;font-size:13px;}
th{background:#0f172a;color:#94a3b8;}
button{background:#0ea5e9;color:#fff;border:none;border-radius:6px;padding:8px 14px;cursor:pointer;font-weight:600;}
</style></head><body>
<h1>Evolution AI — Live 5-Division Dashboard</h1>
<div class="sub">Real-time telemetry from routing_log.db, verification_report.json, memory_trust.db, and node_profile.json</div>
<div class="grid" id="cards"></div>
<button onclick="refreshProfile()">Refresh Node Profile</button>
<h3>Division 5 — Routing Arm Efficiency</h3>
<table id="arms"><thead><tr><th>Arm</th><th>Runs</th><th>Pass %</th><th>Avg Latency (s)</th><th>Avg Tokens</th><th>Pass/sec</th></tr></thead><tbody></tbody></table>
<h3>Division 3 — Memory Trust & Regression Gate</h3>
<table id="lessons"><thead><tr><th>ID</th><th>Status</th><th>Trust</th><th>Helped / Applied</th><th>Regression</th><th>Rule</th></tr></thead><tbody></tbody></table>
<script>
async function load(){
  const d = await (await fetch('/api/divisions')).json();
  document.getElementById('cards').innerHTML = `
    <div class="card"><h3>1. Intelligence Architecture</h3><div class="big">${d.div1_router.arms} Arms</div><div class="muted">${d.div1_router.total_runs} runs · Top: ${d.div1_router.top_arm||'—'}</div></div>
    <div class="card"><h3>2. Autonomous Engineering</h3><div class="big">${d.div2_repo.status}</div><div class="muted">Changed: ${(d.div2_repo.changed_files||[]).join(', ')||'—'}</div></div>
    <div class="card"><h3>3. Learning & Memory</h3><div class="big">${d.div3_memory.trusted} Trusted</div><div class="muted">${d.div3_memory.probationary} probationary · ${d.div3_memory.demoted} demoted</div></div>
    <div class="card"><h3>4. Scientific Integrity</h3><div class="big">${d.div4_verifier.badge}</div><div class="muted">OOD: ${d.div4_verifier.ood_passed} · SHA: ${d.div4_verifier.diff_sha256||'—'}</div></div>
    <div class="card"><h3>5. Efficiency & Node</h3><div class="big">${d.div5_efficiency.tier}</div><div class="muted">${d.div5_efficiency.ram_gb} GB RAM · ${d.div5_efficiency.models.length} models</div></div>`;
  document.querySelector('#arms tbody').innerHTML = (d.div5_efficiency.arms||[]).map(a=>`<tr><td>${a.arm_id}</td><td>${a.runs}</td><td>${a.pass_rate_pct}%</td><td>${a.avg_latency_sec}</td><td>${a.avg_tokens}</td><td>${a.pass_per_sec}</td></tr>`).join('') || '<tr><td colspan="6">No runs yet</td></tr>';
  document.querySelector('#lessons tbody').innerHTML = (d.div3_memory.lessons||[]).map(l=>`<tr><td>${l.lesson_id}</td><td>${l.status}</td><td>${l.trust_score}</td><td>${l.times_helped}/${l.times_applied}</td><td>${l.regression_passed?'PASS':'FAIL'}</td><td>${l.general_rule}</td></tr>`).join('') || '<tr><td colspan="6">No lessons yet</td></tr>';
}
async function refreshProfile(){ await fetch('/api/node/profile',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); load(); }
load();
</script></body></html>"""

import argparse
import json
import os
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





def render_home_html(db_path: str) -> str:
    with sqlite3.connect(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0]
        active = conn.execute("SELECT COUNT(*) FROM lessons WHERE status = 'active'").fetchone()[0]
        helped = conn.execute("SELECT COALESCE(SUM(times_helped), 0) FROM lessons").fetchone()[0]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Evolve AI — The Memory Layer That Makes AI Smarter Every Day</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; line-height: 1.6; }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }}
  nav {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 44px; }}
  .brand {{ font-weight: 800; font-size: 19px; letter-spacing: -0.02em; color: #f8fafc; }}
  .brand span {{ color: #38bdf8; }}
  .nav-links a {{ color: #cbd5e1; text-decoration: none; margin-left: 18px; font-size: 14px; font-weight: 500; }}
  .nav-links a.btn {{ background: #2563eb; color: #fff; padding: 8px 14px; border-radius: 8px; }}
  .hero {{ text-align: center; padding: 16px 0 36px; }}
  .pill {{ display: inline-block; background: #1e293b; border: 1px solid #334155; color: #38bdf8; font-size: 12px; font-weight: 600; padding: 5px 14px; border-radius: 99px; margin-bottom: 18px; }}
  h1 {{ font-size: 42px; line-height: 1.15; margin: 0 0 18px; color: #f8fafc; letter-spacing: -0.03em; }}
  .lead {{ font-size: 19px; color: #94a3b8; max-width: 700px; margin: 0 auto 28px; }}
  .cta-row {{ display: flex; justify-content: center; gap: 12px; flex-wrap: wrap; }}
  .cta {{ background: #2563eb; color: #fff; text-decoration: none; font-weight: 600; padding: 13px 24px; border-radius: 10px; font-size: 15px; }}
  .cta.secondary {{ background: #1e293b; border: 1px solid #334155; color: #e2e8f0; }}
  .compare {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; margin: 36px 0 44px; }}
  .cbox {{ border-radius: 14px; padding: 22px; border: 1px solid #334155; background: #1e293b; }}
  .cbox.evolve {{ background: linear-gradient(145deg, #0b1930, #1e293b); border-color: #2563eb; }}
  .cbox h3 {{ margin: 0 0 10px; font-size: 18px; color: #f8fafc; }}
  .cbox ul {{ margin: 0; padding-left: 18px; color: #cbd5e1; font-size: 14px; }}
  .cbox li {{ margin-bottom: 8px; }}
  .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 28px 0 44px; }}
  .stat {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; text-align: center; }}
  .stat .num {{ font-size: 30px; font-weight: 800; color: #38bdf8; }}
  .stat .lbl {{ font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: .04em; margin-top: 4px; }}
  h2 {{ font-size: 26px; margin: 40px 0 14px; color: #f8fafc; text-align: center; }}
  .sub-h2 {{ text-align: center; color: #94a3b8; max-width: 660px; margin: 0 auto 24px; font-size: 15px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; }}
  .card h3 {{ margin: 0 0 8px; font-size: 16px; color: #f8fafc; }}
  .card p {{ margin: 0; font-size: 14px; color: #cbd5e1; }}
  .join {{ margin-top: 48px; background: linear-gradient(135deg, #1e293b, #0b1220); border: 1px solid #334155; border-radius: 14px; padding: 32px 24px; text-align: center; }}
  .join h2 {{ margin-top: 0; }}
  .join p {{ color: #94a3b8; max-width: 620px; margin: 8px auto 22px; }}
  footer {{ margin-top: 44px; text-align: center; font-size: 13px; color: #64748b; }}
</style>
</head>
<body>
<div class="wrap">
  <nav>
    <div class="brand">Evolve <span>AI</span></div>
    <div class="nav-links">
      <a href="#how">How It Works</a>
      <a href="#join">Why Join</a>
          <a href="/divisions">5 Divisions</a>
      <a href="/dashboard" class="btn">Open Node Dashboard</a>
    </div>
  </nav>

  <section class="hero">
    <div class="pill">Beyond ChatGPT, Gemini &amp; Grok</div>
    <h1>Today's AI is brilliant.<br/>Evolve AI gives it <em>experience</em>.</h1>
    <p class="lead">
      ChatGPT, Gemini, and Grok are like genius students who wake up with amnesia every morning.
      <strong>Evolve AI is the next generation:</strong> whenever a mistake gets fixed and proven to work,
      Evolve saves the lesson—so your AI (and everyone else's) stops repeating it forever.
    </p>
    <div class="cta-row">
      <a class="cta" href="/dashboard">See Your Live Node</a>
      <a class="cta secondary" href="https://github.com/hochart/project-evolve" target="_blank">Join on GitHub</a>
    </div>
  </section>

  <div class="compare">
    <div class="cbox">
      <h3>Today's AI (GPT, Gemini, Grok)</h3>
      <ul>
        <li>Great at talking, guessing, and starting fresh</li>
        <li>Forgets the lesson as soon as you close the chat</li>
        <li>Repeats the same mistakes across millions of users</li>
        <li>Locked inside one giant company's servers</li>
      </ul>
    </div>
    <div class="cbox evolve">
      <h3>Next-Gen: Evolve AI</h3>
      <ul>
        <li>Works <strong>with</strong> any AI model you choose</li>
        <li>Remembers every proven fix as a permanent lesson</li>
        <li>Tests every lesson automatically before trusting it</li>
        <li>Runs privately on your own computer—owned by you</li>
      </ul>
    </div>
  </div>

  <div class="stats">
    <div class="stat"><div class="num">{total}</div><div class="lbl">Lessons Learned</div></div>
    <div class="stat"><div class="num" style="color:#4ade80">{active}</div><div class="lbl">Proven &amp; Active</div></div>
    <div class="stat"><div class="num">{helped}</div><div class="lbl">Repeat Mistakes Stopped</div></div>
  </div>

  <h2 id="how">How It Works (In Plain English)</h2>
  <p class="sub-h2">No AI jargon required. Every node in Evolve AI follows three simple steps.</p>
  <div class="grid">
    <div class="card">
      <h3>1. Learn From Real Mistakes</h3>
      <p>When an AI gets something wrong and finally finds the real fix, Evolve captures the exact lesson in a tiny, reusable note.</p>
    </div>
    <div class="card">
      <h3>2. Prove It Actually Works</h3>
      <p>We never rely on hype or rumors. Before your node accepts any lesson, it runs a real check on your own computer to prove the fix passes.</p>
    </div>
    <div class="card">
      <h3>3. Share the Breakthrough</h3>
      <p>Solve a problem once, and everyone connected to the network benefits. Even when newer AI models come out, your proven memory moves right with you.</p>
    </div>
  </div>

  <section class="join" id="join">
    <h2>Be part of the AI memory people actually own.</h2>
    <p>
      Big AI companies want to rent you intelligence forever. Evolve AI lets you build, verify,
      and keep a growing brain of proven knowledge that gets smarter every day.
    </p>
    <a class="cta" href="/dashboard">Launch Live Node Dashboard</a>
  </section>

  <footer>Evolve AI &middot; Source-Available &middot; Running locally on <code>{db_path}</code></footer>
</div>
</body>
</html>"""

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
  <div style="margin-bottom:10px;"><a href="/" style="color:#38bdf8;text-decoration:none;font-size:13px;">&larr; Home</a></div>
  <h1>Project Evolve — Node Dashboard</h1>
  <div class="sub">Local DB: <code>{db_path}</code> &middot; API: <code>/lessons</code> &middot; <code>/health</code></div>
  <div class="card" style="margin-bottom:16px;padding:12px 16px;">
    <div class="row-inline">
      <input id="apiKeyInput" type="password" placeholder="Optional X-API-Key (only needed if node runs with --api-key)" />
    </div>
  </div>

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
      headers: {{ 'Content-Type': 'application/json', 'X-API-Key': (document.getElementById('apiKeyInput')?.value || '').trim() }},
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

def make_handler(db_path: str, api_key: str = ""):
    def is_authorized(headers) -> bool:
        if not api_key:
            return True
        return headers.get("X-API-Key", "") == api_key
    class LessonHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                html = render_home_html(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            elif self.path == "/dashboard":
                html = render_dashboard_html(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            elif self.path == "/lessons":
                if not is_authorized(self.headers):
                    self.send_response(401)
                    self.end_headers()
                    self.wfile.write(b"Unauthorized")
                    return
                payload = json.dumps(load_active_lessons(db_path)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path == "/api/divisions":
                self._send_json(200, _load_divisions_snapshot())
            elif self.path == "/api/efficiency":
                self._send_json(200, _load_divisions_snapshot()["div5_efficiency"])
            elif self.path == "/api/memory/lessons":
                self._send_json(200, _load_divisions_snapshot()["div3_memory"])
            elif self.path == "/divisions":
                body_html = DIVISIONS_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body_html)))
                self.end_headers()
                self.wfile.write(body_html)
            elif self.path == "/manifest.json":
                data = PWA_MANIFEST.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/manifest+json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif self.path == "/sw.js":
                data = PWA_SW.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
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
            if not is_authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized: invalid or missing X-API-Key"})
                return
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            try:
                body = json.loads(raw)
            except Exception as e:
                self._send_json(400, {"error": f"Invalid JSON: {e}"})
                return

            if self.path == "/api/node/profile":
                import efficiency, json
                from pathlib import Path
                prof = efficiency.build_node_profile()
                (Path(__file__).parent / "node_profile.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
                self._send_json(200, prof)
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


def serve(db_path: str, host: str, port: int, api_key: str = ""):
    key = api_key or os.environ.get("EVOLVE_API_KEY", "")
    server = HTTPServer((host, port), make_handler(db_path, key))
    if key:
        print("Node API-Key auth: ENABLED (X-API-Key required for /lessons, /api/pull, /api/run)")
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
    p_serve.add_argument("--api-key", default="", help="Optional X-API-Key to protect /lessons and /api/*")

    p_pull = sub.add_parser("pull", help="Pull & verify lessons from a peer node")
    p_pull.add_argument("--url", required=True, help="Peer base URL, e.g. http://127.0.0.1:8765")
    p_pull.add_argument("--target-db", default="peer_memory.db")

    args = parser.parse_args()
    if args.cmd == "serve":
        serve(args.db, args.host, args.port, args.api_key)
    else:
        pull(args.url, args.target_db)


if __name__ == "__main__":
    main()
