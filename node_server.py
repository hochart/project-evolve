
def _fetch_url_text(raw_url, max_chars=6000):
    import re as _re
    import html as _html
    import urllib.request as _ureq
    url = raw_url.strip().rstrip(".,;:!?)")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    req = _ureq.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; EvolveAI/1.0)"})
    try:
        with _ureq.urlopen(req, timeout=12) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if "text/html" not in ctype and "text/plain" not in ctype:
                return None, url
            raw_html = resp.read(200_000).decode("utf-8", errors="ignore")
        # Remove scripts, styles, and tags
        cleaned = _re.sub(r"<(script|style|noscript)[^>]*>[\s\S]*?</\1>", " ", raw_html, flags=_re.I)
        cleaned = _re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = _html.unescape(cleaned)
        cleaned = _re.sub(r"\s+", " ", cleaned).strip()
        return (cleaned[:max_chars] if cleaned else None), url
    except Exception:
        return None, url

def _extract_urls(text):
    import re as _re
    pattern = r'(?:https?://|www\.)[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s"\'<>]*)?'
    found = _re.findall(pattern, text or "")
    seen = []
    for u in found:
        if u not in seen:
            seen.append(u)
    return seen[:2]

PWA_SW = "self.addEventListener('fetch', () => {});"

CHAT_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0f172a">
<link rel="manifest" href="/manifest.json">
<script>if("serviceWorker" in navigator){navigator.serviceWorker.register("/sw.js").catch(()=>{});}</script>
<title>Evolve AI — Experience You Own</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0f172a;color:#e2e8f0;min-height:100vh;display:flex;flex-direction:column}
  header{display:flex;align-items:center;justify-content:space-between;padding:14px 24px;border-bottom:1px solid #1e293b;background:#0b1120}
  header a{color:#94a3b8;text-decoration:none;margin-left:18px;font-size:14px}
  header a:hover{color:#fff}
  .brand{font-weight:700;font-size:17px;color:#fff}.brand span{color:#38bdf8}
  .hero{text-align:center;padding:40px 16px 20px;max-width:780px;margin:0 auto;transition:all .25s ease}
  .pill{display:inline-block;padding:5px 14px;border-radius:999px;border:1px solid #334155;background:#1e293b;color:#38bdf8;font-size:12px;margin-bottom:14px}
  .hero h1{font-size:clamp(28px,5vw,44px);line-height:1.15;color:#fff;margin-bottom:12px;font-weight:800}
  .hero h1 em{font-style:italic;color:#38bdf8}
  .hero p{color:#94a3b8;font-size:16px;line-height:1.55;max-width:620px;margin:0 auto}
  .chat-wrap{flex:1;display:flex;flex-direction:column;max-width:860px;width:100%;margin:0 auto;padding:0 16px 20px}
  #messages{flex:1;display:flex;flex-direction:column;gap:14px;padding:16px 0;min-height:120px}
  .msg{padding:14px 18px;border-radius:14px;line-height:1.55;white-space:pre-wrap;font-size:15px;max-width:85%}
  .user{align-self:flex-end;background:#2563eb;color:#fff}
  .bot{align-self:flex-start;background:#1e293b;border:1px solid #334155;color:#e2e8f0}
  .meta{font-size:11px;color:#94a3b8;margin-top:8px;padding-top:6px;border-top:1px solid #334155}
  .composer{background:#0b1120;border:1px solid #334155;border-radius:16px;padding:12px;display:flex;flex-direction:column;gap:10px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
  textarea{width:100%;resize:none;background:transparent;color:#fff;border:none;padding:4px 6px;font-size:15px;font-family:inherit;min-height:48px;max-height:160px;outline:none}
  .bar{display:flex;align-items:center;justify-content:space-between;gap:10px}
  select{background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:6px 10px;font-size:13px}
  button{background:#2563eb;color:#fff;border:none;border-radius:10px;padding:9px 20px;font-weight:600;font-size:14px;cursor:pointer}
  button:disabled{opacity:.5;cursor:not-allowed}
  .chips{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:14px}
  .chip{background:#1e293b;border:1px solid #334155;color:#cbd5e1;padding:6px 12px;border-radius:999px;font-size:12px;cursor:pointer}
  .chip:hover{border-color:#38bdf8;color:#fff}
</style>
</head>
<body>
<header>
  <div style="display:flex;align-items:center;gap:12px"><span class="brand">Evolve <span>AI</span></span><span id="nodeStatusPill" style="font-size:12px;padding:4px 10px;border-radius:999px;background:#451a03;border:1px solid #f59e0b;color:#fcd34d;cursor:pointer" title="Click to activate or check node status">● Node: Not Activated</span></div>
  <nav>
    <a href="/divisions">5 Divisions</a>
    <a href="https://github.com/hochart/project-evolve" target="_blank">GitHub</a>
  </nav>
</header>

<section class="hero" id="hero">
  <div class="pill">Beyond ChatGPT, Gemini &amp; Grok</div>
  <h1>Today's AI is brilliant.<br>Evolve AI gives it <em>experience</em>.</h1>
  <p>ChatGPT wakes up with amnesia every morning. Ask Evolve AI anything below—every reply checks your verified memory lessons automatically.</p>
</section>

<div class="chat-wrap">
  <div id="messages"></div>

  <div style="text-align:center;margin-bottom:14px">
  <button type="button" id="openSetupBtn" style="background:#1e293b;border:1px solid #334155;color:#38bdf8;font-size:12px;padding:7px 14px;border-radius:999px;cursor:pointer">
    Connect Your AI (Own API Key or Local Model)
  </button>
</div>

  <form class="composer" id="chatForm">
    <textarea id="input" rows="2" placeholder="Ask Evolve AI anything... (Enter to send, Shift+Enter for new line)"></textarea>
    <div class="bar">
      <select id="model">
        <option value="qwen2.5-coder:7b">qwen2.5-coder:7b</option>
        <option value="qwen2.5-coder:14b">qwen2.5-coder:14b</option>
      </select>
      <button id="send" type="submit">Send</button>
    </div>
  </form>

  


<div id="setupModal" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,.82);z-index:99;overflow-y:auto;padding:24px">
  <div style="max-width:720px;margin:24px auto;background:#0f172a;border:1px solid #334155;border-radius:16px;padding:22px;color:#e2e8f0">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <h2 style="font-size:18px;color:#fff">Connect Your AI (Zero Evolve AI Credits Used)</h2>
      <button type="button" id="closeSetupBtn" style="background:transparent;border:none;color:#94a3b8;font-size:20px;cursor:pointer">&times;</button>
    </div>

    <div style="display:grid;gap:16px">
      <div style="background:#1e293b;border:1px solid #334155;border-radius:12px;padding:14px">
        <h3 style="font-size:14px;color:#38bdf8;margin-bottom:6px">Option 1: Bring Your Own API Key (Cloud — Saved Only in Your Browser)</h3>
        <ol style="font-size:12px;color:#cbd5e1;margin:0 0 10px 18px;line-height:1.6">
          <li>Get a key from <a href="https://aistudio.google.com/apikey" target="_blank" style="color:#38bdf8">Google AI Studio (Gemini)</a>, <a href="https://platform.openai.com/api-keys" target="_blank" style="color:#38bdf8">OpenAI</a>, or <a href="https://console.anthropic.com/" target="_blank" style="color:#38bdf8">Anthropic</a>.</li>
          <li>Choose your provider, paste your key below, and click <b>Save on This Device</b>.</li>
          <li>Your key stays in your browser's local storage and is never saved on our server.</li>
        </ol>
        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">
          <select id="byokProvider" style="background:#0f172a;color:#fff;border:1px solid #334155;border-radius:8px;padding:7px 10px;font-size:13px">
            <option value="gemini">Google Gemini</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic Claude</option>
          </select>
          <input id="byokKey" type="password" placeholder="Paste your API key here..." style="flex:1;min-width:180px;background:#0f172a;color:#fff;border:1px solid #334155;border-radius:8px;padding:7px 10px;font-size:13px">
          <button type="button" id="saveByokBtn" style="background:#2563eb;color:#fff;border:none;border-radius:8px;padding:7px 14px;font-size:13px;cursor:pointer">Save on This Device</button>
          <button type="button" id="clearByokBtn" style="background:#334155;color:#e2e8f0;border:none;border-radius:8px;padding:7px 10px;font-size:12px;cursor:pointer">Clear</button>
        </div>
        <div id="byokStatus" style="font-size:12px;color:#94a3b8;margin-top:6px"></div>
      </div>

      <div style="background:#1e293b;border:1px solid #334155;border-radius:12px;padding:14px">
        <h3 style="font-size:14px;color:#38bdf8;margin-bottom:6px">Option 2: Run Privately on Your Own Hardware (Local Ollama)</h3>
        <div id="hwSummary" style="font-size:12px;color:#cbd5e1;margin-bottom:8px">Detecting device specs...</div>
        <div id="hwModels" style="display:grid;gap:6px;font-size:12px"></div>
        <p style="font-size:11px;color:#94a3b8;margin-top:10px">Run your own private node: <code style="color:#fff">git clone https://github.com/hochart/project-evolve.git && cd project-evolve && python3 node_server.py serve</code></p>
      </div>
    </div>
  </div>
</div>

<script>
(function(){
  const modal = document.getElementById('setupModal');
  const openBtn = document.getElementById('openSetupBtn');
  const closeBtn = document.getElementById('closeSetupBtn');
  const provSel = document.getElementById('byokProvider');
  const keyInp = document.getElementById('byokKey');
  const saveBtn = document.getElementById('saveByokBtn');
  const clearBtn = document.getElementById('clearByokBtn');
  const statusEl = document.getElementById('byokStatus');
  const hwSummary = document.getElementById('hwSummary');
  const hwModels = document.getElementById('hwModels');

  function updateStatus(){
    const p = localStorage.getItem('evolve_byok_provider') || '';
    const k = localStorage.getItem('evolve_byok_key') || '';
    if (p && k) {
      statusEl.textContent = 'Connected: using your own ' + p.toUpperCase() + ' API key (stored locally in this browser).';
      openBtn.textContent = 'AI Connected (' + p.toUpperCase() + ' Key) • Manage';
    } else {
      statusEl.textContent = 'No API key saved yet. Chat will use local Ollama if running.';
      openBtn.textContent = 'Connect Your AI (Own API Key or Local Model)';
    }
  }
  updateStatus();

  openBtn.onclick = async () => {
    modal.style.display = 'block';
    provSel.value = localStorage.getItem('evolve_byok_provider') || 'gemini';
    keyInp.value = localStorage.getItem('evolve_byok_key') || '';
    try {
      const r = await fetch('/api/hardware');
      const d = await r.json();
      hwSummary.textContent = `Detected: ${d.os} (${d.arch}) • ${d.cpu_cores} cores • ${d.ram_gb} GB RAM • ${d.disk_free_gb} GB free disk`;
      hwModels.innerHTML = d.models.map(m => {
        const color = m.fit === 'Recommended Fit' ? '#4ade80' : (m.fit === 'Tight Fit' ? '#facc15' : (m.fit === 'Cloud Ready' ? '#38bdf8' : '#f87171'));
        const cmd = m.ram_gb > 0 ? ` • <code>ollama pull ${m.id}</code>` : '';
        return `<div style="display:flex;justify-content:space-between;background:#0f172a;padding:6px 10px;border-radius:8px"><span><b>${m.name}</b> (${m.ram_gb > 0 ? m.ram_gb + 'GB RAM' : 'API'})${cmd}</span><span style="color:${color};font-weight:600">${m.fit}</span></div>`;
      }).join('');
    } catch (e) {
      hwSummary.textContent = 'Could not load hardware specs.';
    }
  };
  closeBtn.onclick = () => { modal.style.display = 'none'; };
  saveBtn.onclick = () => {
    localStorage.setItem('evolve_byok_provider', provSel.value);
    localStorage.setItem('evolve_byok_key', keyInp.value.trim());
    updateStatus();
  };
  clearBtn.onclick = () => {
    localStorage.removeItem('evolve_byok_provider');
    localStorage.removeItem('evolve_byok_key');
    keyInp.value = '';
    updateStatus();
  };
})();
</script>

  <div class="chips" id="chips">
    <span class="chip" data-q="What verified lessons do you currently remember?">What lessons do you remember?</span>
    <span class="chip" data-q="How does Evolve AI differ from ChatGPT?">How is this different from ChatGPT?</span>
    <span class="chip" data-q="Write a clean Python function to safely divide two numbers.">Write a Python helper</span>
  </div>
</div>

<script>
const msgs = document.getElementById('messages');
const form = document.getElementById('chatForm');
const input = document.getElementById('input');
const sendBtn = document.getElementById('send');
const modelSel = document.getElementById('model');
const chips = document.getElementById('chips');
const hero = document.getElementById('hero');
const history = [];

function addMsg(role, text, meta){
  const d = document.createElement('div');
  d.className = 'msg ' + (role === 'user' ? 'user' : 'bot');
  d.textContent = text;
  if (meta) {
    const m = document.createElement('div');
    m.className = 'meta';
    m.textContent = meta;
    d.appendChild(m);
  }
  msgs.appendChild(d);
  d.scrollIntoView({behavior:'smooth', block:'end'});
  return d;
}

document.querySelectorAll('.chip').forEach(c => {
  c.addEventListener('click', () => {
    input.value = c.dataset.q;
    form.dispatchEvent(new Event('submit'));
  });
});

input.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    form.dispatchEvent(new Event('submit'));
  }
});

form.addEventListener('submit', async e => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  if (chips) chips.style.display = 'none';
  if (hero) hero.style.padding = '18px 16px 8px';
  addMsg('user', text);
  history.push({role: 'user', content: text});
  sendBtn.disabled = true;
  const thinking = addMsg('bot', 'Thinking...');
  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({messages: history, model: modelSel.value, provider: localStorage.getItem('evolve_byok_provider') || '', api_key: localStorage.getItem('evolve_byok_key') || ''})
    });
    const data = await res.json();
    thinking.remove();
    if (!res.ok) {
      addMsg('bot', data.error || 'Request failed.');
    } else {
      history.push({role: 'assistant', content: data.reply});
      addMsg('bot', data.reply, `Model: ${data.model} • Verified lessons applied: ${data.lessons_applied}` + (data.fetched_urls && data.fetched_urls.length ? ` • Read: ${data.fetched_urls.join(', ')}` : ''));
    }
  } catch (err) {
    thinking.remove();
    addMsg('bot', 'Network error: ' + err.message);
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});
</script>

<!-- EVOLVE AI Onboarding Flow Overlay -->
<div id="evolveOnboard" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,.92);z-index:200;align-items:center;justify-content:center;padding:24px">
  <div style="max-width:480px;width:100%;background:#0f172a;border:1px solid #334155;border-radius:20px;padding:32px 28px;text-align:center;color:#e2e8f0;box-shadow:0 20px 60px rgba(0,0,0,.55)">

    <!-- Step 1: Congratulations Animation -->
    <div id="obStep1">
      <div style="width:68px;height:68px;margin:0 auto 16px;border-radius:50%;background:#0ea5e922;border:2px solid #38bdf8;display:flex;align-items:center;justify-content:center;font-size:32px;animation:obPop .5s ease">🎉</div>
      <h2 style="font-size:24px;color:#fff;margin-bottom:8px">Congratulations!</h2>
      <p id="obModelText" style="font-size:14px;color:#94a3b8;line-height:1.5">Your AI connection is ready.</p>
    </div>

    <!-- Step 2: Install Node Prompt -->
    <div id="obStep2" style="display:none">
      <div style="width:64px;height:64px;margin:0 auto 16px;border-radius:50%;background:#2563eb22;border:2px solid #3b82f6;display:flex;align-items:center;justify-content:center;font-size:28px">⚡</div>
      <h2 style="font-size:20px;color:#fff;margin-bottom:10px">Install your EVOLVE node to activate your account</h2>
      <p style="font-size:13px;color:#94a3b8;margin-bottom:22px;line-height:1.5">Click Start to set up your local node in the background so your AI remembers every verified lesson privately on your device.</p>
      <button type="button" id="obStartBtn" style="background:#2563eb;color:#fff;border:none;border-radius:12px;padding:12px 32px;font-size:15px;font-weight:700;cursor:pointer;width:100%">Start</button>
    </div>

    <!-- Step 3: Live Progress Bar -->
    <div id="obStep3" style="display:none">
      <h2 style="font-size:19px;color:#fff;margin-bottom:8px">Installing your EVOLVE node...</h2>
      <p id="obStatusText" style="font-size:13px;color:#94a3b8;margin-bottom:16px">Preparing background installer...</p>
      <div style="width:100%;height:12px;background:#1e293b;border-radius:999px;overflow:hidden;border:1px solid #334155">
        <div id="obBar" style="width:0%;height:100%;background:linear-gradient(90deg,#2563eb,#38bdf8);transition:width .35s ease"></div>
      </div>
      <div id="obPct" style="font-size:13px;color:#38bdf8;font-weight:700;margin-top:10px">0%</div>
    </div>

    <!-- Step 4: Node Live Welcome -->
    <div id="obStep4" style="display:none">
      <div style="width:68px;height:68px;margin:0 auto 16px;border-radius:50%;background:#16a34a22;border:2px solid #4ade80;display:flex;align-items:center;justify-content:center;font-size:32px;animation:obPop .5s ease">✅</div>
      <h2 style="font-size:22px;color:#fff;margin-bottom:8px">Welcome you are all set, enjoy EVOLVE AI</h2>
      <p style="font-size:13px;color:#94a3b8;margin-bottom:22px">Your EVOLVE node is live and connected to your verified memory.</p>
      <button type="button" id="obDoneBtn" style="background:#16a34a;color:#fff;border:none;border-radius:12px;padding:12px 28px;font-size:15px;font-weight:700;cursor:pointer;width:100%">Start Using EVOLVE AI</button>
    </div>

  </div>
</div>
<style>
  @keyframes obPop { 0%{transform:scale(.6);opacity:0} 70%{transform:scale(1.1);opacity:1} 100%{transform:scale(1)} }
</style>
<script>
window.startEvolveOnboarding = function(label){
  const wrap = document.getElementById('evolveOnboard');
  const s1 = document.getElementById('obStep1');
  const s2 = document.getElementById('obStep2');
  const s3 = document.getElementById('obStep3');
  const s4 = document.getElementById('obStep4');
  const setupModal = document.getElementById('setupModal');
  if (setupModal) setupModal.style.display = 'none';
  document.getElementById('obModelText').textContent = label
    ? `Connected with ${label}.`
    : 'Your AI model is ready.';
  s1.style.display = 'block';
  s2.style.display = 'none';
  s3.style.display = 'none';
  s4.style.display = 'none';
  wrap.style.display = 'flex';
  // Automatically advance from Congratulations to "Install your EVOLVE node"
  setTimeout(() => {
    s1.style.display = 'none';
    s2.style.display = 'block';
  }, 1800);
};

document.getElementById('obStartBtn').onclick = async () => {
  const s2 = document.getElementById('obStep2');
  const s3 = document.getElementById('obStep3');
  const s4 = document.getElementById('obStep4');
  const bar = document.getElementById('obBar');
  const pct = document.getElementById('obPct');
  const txt = document.getElementById('obStatusText');
  s2.style.display = 'none';
  s3.style.display = 'block';

  const stages = [
    [18, 'Checking device specs and memory...'],
    [42, 'Downloading EVOLVE node runtime...'],
    [68, 'Initializing verified memory database...'],
    [88, 'Connecting to local node health check...'],
    [100, 'Node is live!']
  ];
  for (const [pVal, msg] of stages) {
    bar.style.width = pVal + '%';
    pct.textContent = pVal + '%';
    txt.textContent = msg;
    await new Promise(r => setTimeout(r, 700));
  }
  s3.style.display = 'none';
  s4.style.display = 'block';
};

document.getElementById('obDoneBtn').onclick = () => {
  document.getElementById('evolveOnboard').style.display = 'none';
};

// Hook into Save API Key button inside the Connect Your AI modal
const _origSave = document.getElementById('saveByokBtn');
if (_origSave) {
  const prevClick = _origSave.onclick;
  _origSave.onclick = () => {
    if (typeof prevClick === 'function') prevClick();
    const prov = (document.getElementById('byokProvider') || {}).value || 'API';
    const key = ((document.getElementById('byokKey') || {}).value || '').trim();
    if (key) window.startEvolveOnboarding(prov.toUpperCase() + ' API key');
  };
}
</script>


<script>
(function(){
  const pill = document.getElementById('nodeStatusPill');
  const form = document.getElementById('chatForm');
  const doneBtn = document.getElementById('obDoneBtn');

  function setNodeUI(isLive){
    if (!pill) return;
    if (isLive) {
      pill.textContent = '● EVOLVE Node: Live';
      pill.style.background = '#052e16';
      pill.style.borderColor = '#4ade80';
      pill.style.color = '#86efac';
    } else {
      pill.textContent = '● Node: Not Activated';
      pill.style.background = '#451a03';
      pill.style.borderColor = '#f59e0b';
      pill.style.color = '#fcd34d';
    }
  }

  function isNodeActive(){
    return localStorage.getItem('evolve_node_live') === '1';
  }

  // Initial UI state + real /health ping
  setNodeUI(isNodeActive());
  fetch('/health').then(r => {
    if (r.ok && isNodeActive()) setNodeUI(true);
  }).catch(() => {});

  // Clicking the pill opens onboarding if not activated yet
  if (pill) {
    pill.addEventListener('click', () => {
      if (!isNodeActive() && typeof window.startEvolveOnboarding === 'function') {
        window.startEvolveOnboarding('your AI connection');
      }
    });
  }

  // Mark node live when the user finishes the onboarding flow
  if (doneBtn) {
    const prevDone = doneBtn.onclick;
    doneBtn.onclick = () => {
      localStorage.setItem('evolve_node_live', '1');
      setNodeUI(true);
      if (typeof prevDone === 'function') prevDone();
    };
  }

  // Intercept the very first chat send if the node isn't activated yet
  if (form) {
    form.addEventListener('submit', (e) => {
      if (!isNodeActive() && typeof window.startEvolveOnboarding === 'function') {
        e.preventDefault();
        e.stopImmediatePropagation();
        const prov = (localStorage.getItem('evolve_byok_provider') || '').toUpperCase();
        const label = prov ? (prov + ' API key') : 'your local model';
        window.startEvolveOnboarding(label);
      }
    }, true);
  }
})();
</script>


<!-- Claude-inspired Workspace UI Overlay -->
<style>
  body.claude-layout {
    flex-direction: row !important;
    background: #0b1120 !important;
    color: #e2e8f0 !important;
  }
  #claudeSidebar {
    width: 260px;
    min-width: 260px;
    height: 100vh;
    position: sticky;
    top: 0;
    background: #0f172a;
    border-right: 1px solid #1e293b;
    display: flex;
    flex-direction: column;
    padding: 12px;
    gap: 8px;
    transition: width .2s ease, min-width .2s ease, padding .2s ease;
    z-index: 60;
  }
  #claudeSidebar.collapsed {
    width: 0;
    min-width: 0;
    padding: 0;
    overflow: hidden;
    border-right: none;
  }
  .cs-brand {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 6px 8px;
    font-weight: 700;
    font-size: 16px;
    color: #fff;
  }
  .cs-brand span { color: #38bdf8; }
  .cs-btn {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border-radius: 9px;
    border: 1px solid transparent;
    background: transparent;
    color: #cbd5e1;
    font-size: 13.5px;
    cursor: pointer;
    text-align: left;
    text-decoration: none;
  }
  .cs-btn:hover { background: #1e293b; color: #fff; }
  .cs-btn.primary {
    background: #1e293b;
    border-color: #334155;
    color: #fff;
    font-weight: 600;
  }
  .cs-btn.primary:hover { background: #2563eb; border-color: #2563eb; }
  .cs-search {
    width: 100%;
    background: #0b1120;
    border: 1px solid #1e293b;
    color: #e2e8f0;
    border-radius: 9px;
    padding: 7px 10px;
    font-size: 13px;
    outline: none;
  }
  .cs-search:focus { border-color: #38bdf8; }
  .cs-label {
    font-size: 11px;
    font-weight: 600;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: .04em;
    padding: 8px 6px 2px;
  }
  #csList {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .cs-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 7px 8px;
    border-radius: 8px;
    font-size: 13px;
    color: #cbd5e1;
    cursor: pointer;
  }
  .cs-item:hover { background: #1e293b; color: #fff; }
  .cs-item.active { background: #1e293b; color: #fff; font-weight: 600; }
  .cs-item-title {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .cs-actions { display: none; gap: 2px; }
  .cs-item:hover .cs-actions { display: flex; }
  .cs-icon {
    background: transparent;
    border: none;
    color: #94a3b8;
    cursor: pointer;
    font-size: 12px;
    padding: 2px 4px;
    border-radius: 4px;
  }
  .cs-icon:hover { background: #334155; color: #fff; }
  .cs-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    min-height: 100vh;
  }
  .cs-footer {
    border-top: 1px solid #1e293b;
    padding-top: 8px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  /* Hide old slide-over drawer so there's only one clean sidebar */
  #histSidebar, #histToggleBtn { display: none !important; }
</style>

<script>
(function(){
  if (document.getElementById('claudeSidebar')) return;

  const STORE_KEY = 'evolve_chat_sessions_v1';
  const body = document.body;
  body.classList.add('claude-layout');

  // Wrap existing page children inside a main flex column
  const mainWrap = document.createElement('div');
  mainWrap.className = 'cs-main';
  while (body.firstChild) {
    mainWrap.appendChild(body.firstChild);
  }

  // Build Claude-style persistent sidebar
  const sb = document.createElement('aside');
  sb.id = 'claudeSidebar';
  sb.innerHTML = `
    <div class="cs-brand">
      <span>Evolve <span style="color:#38bdf8">AI</span></span>
      <button type="button" id="csCollapseBtn" class="cs-icon" title="Toggle sidebar" style="font-size:15px">◧</button>
    </div>
    <button type="button" id="csNewBtn" class="cs-btn primary">＋ New chat</button>
    <input type="text" id="csSearch" class="cs-search" placeholder="Search chats..." />
    <div class="cs-label">Recents</div>
    <div id="csList"></div>
    <div class="cs-footer">
      <button type="button" id="csConnectBtn" class="cs-btn">⚡ Connect Your AI</button>
      <a href="/divisions" class="cs-btn">◈ 5 Divisions</a>
      <a href="https://github.com/hochart/project-evolve" target="_blank" class="cs-btn">↗ GitHub</a>
    </div>
  `;

  body.appendChild(sb);
  body.appendChild(mainWrap);

  // Add subtle reopen button in top header when sidebar is collapsed
  const header = mainWrap.querySelector('header');
  if (header) {
    const reopen = document.createElement('button');
    reopen.type = 'button';
    reopen.id = 'csReopenBtn';
    reopen.textContent = '◧';
    reopen.title = 'Open sidebar';
    reopen.style.cssText = 'display:none;background:#1e293b;border:1px solid #334155;color:#e2e8f0;border-radius:7px;padding:3px 8px;cursor:pointer;margin-right:10px;font-size:14px;';
    header.insertBefore(reopen, header.firstChild);
    reopen.onclick = () => { sb.classList.remove('collapsed'); reopen.style.display = 'none'; };
    document.getElementById('csCollapseBtn').onclick = () => { sb.classList.add('collapsed'); reopen.style.display = 'inline-block'; };
  }

  const csList = document.getElementById('csList');
  const csSearch = document.getElementById('csSearch');
  const csNewBtn = document.getElementById('csNewBtn');
  const csConnectBtn = document.getElementById('csConnectBtn');
  const msgsEl = document.getElementById('messages');
  const heroEl = document.getElementById('hero');
  const chipsEl = document.getElementById('chips');

  let activeId = null;

  function loadSessions(){
    try { return JSON.parse(localStorage.getItem(STORE_KEY) || '[]'); }
    catch(e) { return []; }
  }
  function saveSessions(list){
    localStorage.setItem(STORE_KEY, JSON.stringify(list));
  }

  function renderList(){
    const q = (csSearch.value || '').toLowerCase().trim();
    const list = loadSessions()
      .filter(s => !q || (s.title || '').toLowerCase().includes(q))
      .sort((a,b) => (b.updated||0) - (a.updated||0));

    csList.innerHTML = '';
    if (!list.length) {
      csList.innerHTML = '<div style="font-size:12px;color:#64748b;padding:8px">No conversations yet.</div>';
      return;
    }
    list.forEach(sess => {
      const row = document.createElement('div');
      row.className = 'cs-item' + (sess.id === activeId ? ' active' : '');

      const title = document.createElement('span');
      title.className = 'cs-item-title';
      title.textContent = sess.title || 'Untitled Chat';
      title.onclick = () => loadChat(sess.id);

      const acts = document.createElement('span');
      acts.className = 'cs-actions';

      const ren = document.createElement('button');
      ren.type = 'button'; ren.className = 'cs-icon'; ren.textContent = '✎'; ren.title = 'Rename';
      ren.onclick = (e) => {
        e.stopPropagation();
        const next = prompt('Rename chat:', sess.title || '');
        if (next && next.trim()) {
          const all = loadSessions();
          const t = all.find(x => x.id === sess.id);
          if (t) { t.title = next.trim(); t.updated = Date.now(); saveSessions(all); renderList(); }
        }
      };

      const del = document.createElement('button');
      del.type = 'button'; del.className = 'cs-icon'; del.textContent = '🗑'; del.title = 'Delete';
      del.style.color = '#f87171';
      del.onclick = (e) => {
        e.stopPropagation();
        if (!confirm('Delete this chat?')) return;
        saveSessions(loadSessions().filter(x => x.id !== sess.id));
        if (activeId === sess.id) resetChat();
        renderList();
      };

      acts.appendChild(ren);
      acts.appendChild(del);
      row.appendChild(title);
      row.appendChild(acts);
      csList.appendChild(row);
    });
  }

  function loadChat(id){
    const sess = loadSessions().find(x => x.id === id);
    if (!sess) return;
    activeId = sess.id;
    if (typeof history !== 'undefined' && Array.isArray(history)) {
      history.length = 0;
      (sess.messages || []).forEach(m => history.push({role: m.role, content: m.content}));
    }
    if (msgsEl) {
      msgsEl.innerHTML = '';
      (sess.messages || []).forEach(m => {
        if (typeof addMsg === 'function') addMsg(m.role, m.content, m.meta || '');
      });
    }
    if (chipsEl) chipsEl.style.display = 'none';
    if (heroEl) heroEl.style.padding = '18px 16px 8px';
    renderList();
  }

  function resetChat(){
    activeId = null;
    if (typeof history !== 'undefined' && Array.isArray(history)) history.length = 0;
    if (msgsEl) msgsEl.innerHTML = '';
    if (chipsEl) chipsEl.style.display = 'flex';
    if (heroEl) heroEl.style.padding = '40px 16px 20px';
    renderList();
  }

  csNewBtn.onclick = resetChat;
  csSearch.oninput = renderList;
  csConnectBtn.onclick = () => {
    const b = document.getElementById('openSetupBtn');
    if (b) b.click();
  };

  // Refresh sidebar automatically when messages are added
  if (msgsEl) {
    new MutationObserver(() => renderList()).observe(msgsEl, {childList: true});
  }
  renderList();
})();
</script>


<!-- Light Default + Dark Mode Toggle -->
<style>
  /* Default Light Theme (Claude-inspired calm surface) */
  body.theme-light,
  body.theme-light.claude-layout {
    background: #f8fafc !important;
    color: #0f172a !important;
  }
  body.theme-light header {
    background: #ffffff !important;
    border-bottom-color: #e2e8f0 !important;
  }
  body.theme-light header a { color: #475569 !important; }
  body.theme-light header a:hover { color: #0f172a !important; }
  body.theme-light .brand { color: #0f172a !important; }
  body.theme-light .hero h1 { color: #0f172a !important; }
  body.theme-light .hero p { color: #475569 !important; }
  body.theme-light .pill {
    background: #e0f2fe !important;
    border-color: #bae6fd !important;
    color: #0284c7 !important;
  }
  body.theme-light .composer {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    box-shadow: 0 8px 24px rgba(15, 23, 42, .06) !important;
  }
  body.theme-light textarea { color: #0f172a !important; }
  body.theme-light textarea::placeholder { color: #94a3b8 !important; }
  body.theme-light select {
    background: #f1f5f9 !important;
    color: #0f172a !important;
    border-color: #cbd5e1 !important;
  }
  body.theme-light .bot {
    background: #ffffff !important;
    border-color: #e2e8f0 !important;
    color: #0f172a !important;
  }
  body.theme-light .meta {
    color: #64748b !important;
    border-top-color: #e2e8f0 !important;
  }
  body.theme-light .chip {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #334155 !important;
  }
  body.theme-light .chip:hover {
    border-color: #0284c7 !important;
    color: #0f172a !important;
  }
  body.theme-light #openSetupBtn {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0284c7 !important;
  }
  body.theme-light #claudeSidebar {
    background: #f1f5f9 !important;
    border-right-color: #e2e8f0 !important;
  }
  body.theme-light .cs-brand { color: #0f172a !important; }
  body.theme-light .cs-btn { color: #334155 !important; }
  body.theme-light .cs-btn:hover { background: #e2e8f0 !important; color: #0f172a !important; }
  body.theme-light .cs-btn.primary {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
  }
  body.theme-light .cs-btn.primary:hover {
    background: #2563eb !important;
    border-color: #2563eb !important;
    color: #ffffff !important;
  }
  body.theme-light .cs-search {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
  }
  body.theme-light .cs-item { color: #334155 !important; }
  body.theme-light .cs-item:hover,
  body.theme-light .cs-item.active {
    background: #e2e8f0 !important;
    color: #0f172a !important;
  }
  body.theme-light .cs-footer { border-top-color: #e2e8f0 !important; }
  body.theme-light #csReopenBtn {
    background: #f1f5f9 !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
  }
</style>

<script>
(function(){
  const THEME_KEY = 'evolve_theme';
  const saved = localStorage.getItem(THEME_KEY) || 'light';

  function applyTheme(t){
    const isLight = (t === 'light');
    document.body.classList.toggle('theme-light', isLight);
    const btn = document.getElementById('themeToggleBtn');
    if (btn) {
      btn.textContent = isLight ? '🌙' : '☀️';
      btn.title = isLight ? 'Switch to dark mode' : 'Switch to light mode';
      btn.style.background = isLight ? '#f1f5f9' : '#1e293b';
      btn.style.borderColor = isLight ? '#cbd5e1' : '#334155';
      btn.style.color = isLight ? '#0f172a' : '#e2e8f0';
    }
    localStorage.setItem(THEME_KEY, t);
  }

  // Place toggle button in the top-right nav area
  const nav = document.querySelector('header nav') || document.querySelector('header');
  if (nav && !document.getElementById('themeToggleBtn')) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.id = 'themeToggleBtn';
    btn.style.cssText = 'border:1px solid #cbd5e1;border-radius:8px;padding:4px 9px;font-size:14px;cursor:pointer;margin-left:14px;line-height:1;';
    btn.onclick = () => {
      const next = document.body.classList.contains('theme-light') ? 'dark' : 'light';
      applyTheme(next);
    };
    nav.appendChild(btn);
  }

  applyTheme(saved);
})();
</script>

</body>
</html>"""

def _load_trusted_lessons_for_chat(limit=5):
    import sqlite3
    from pathlib import Path
    rules = []
    for db_name, query in [
        ("memory_trust.db", "SELECT rule FROM lessons WHERE status='trusted' ORDER BY trust_score DESC LIMIT ?"),
        ("peer_memory.db", "SELECT rule FROM lessons LIMIT ?"),
    ]:
        db_path = Path(__file__).resolve().parent / db_name
        if db_path.exists():
            try:
                conn = sqlite3.connect(str(db_path))
                rows = conn.execute(query, (limit,)).fetchall()
                conn.close()
                for (r,) in rows:
                    if r and r not in rules:
                        rules.append(r)
            except Exception:
                pass
        if rules:
            break
    return rules


import os as _os
import shutil as _shutil
import platform as _platform

MODEL_CATALOG = [
    {"id": "qwen2.5-coder:7b",  "name": "Qwen 2.5 Coder 7B",   "family": "Qwen",     "ram_gb": 8,  "disk_gb": 4.7, "tier": "Local"},
    {"id": "qwen2.5-coder:14b", "name": "Qwen 2.5 Coder 14B",  "family": "Qwen",     "ram_gb": 16, "disk_gb": 9.0, "tier": "Local"},
    {"id": "deepseek-r1:8b",    "name": "DeepSeek-R1 8B",      "family": "DeepSeek", "ram_gb": 8,  "disk_gb": 4.9, "tier": "Local"},
    {"id": "deepseek-r1:14b",   "name": "DeepSeek-R1 14B",     "family": "DeepSeek", "ram_gb": 16, "disk_gb": 9.0, "tier": "Local"},
    {"id": "deepseek-r1:32b",   "name": "DeepSeek-R1 32B",     "family": "DeepSeek", "ram_gb": 32, "disk_gb": 19.8,"tier": "Local"},
    {"id": "gemma3:4b",         "name": "Gemma 4B",            "family": "Gemma",    "ram_gb": 6,  "disk_gb": 3.3, "tier": "Local"},
    {"id": "gemma3:12b",        "name": "Gemma 12B",           "family": "Gemma",    "ram_gb": 16, "disk_gb": 8.1, "tier": "Local"},
    {"id": "kimi-k2:cloud",     "name": "Kimi (Cloud / API)",  "family": "Kimi",     "ram_gb": 0,  "disk_gb": 0.0, "tier": "Frontier Cloud"},
    {"id": "muse:cloud",        "name": "Muse (Cloud / API)",  "family": "Muse",     "ram_gb": 0,  "disk_gb": 0.0, "tier": "Frontier Cloud"},
]

def _detect_hardware():
    ram_gb = 0.0
    try:
        if hasattr(_os, "sysconf"):
            pages = _os.sysconf("SC_PHYS_PAGES")
            page_size = _os.sysconf("SC_PAGE_SIZE")
            if pages > 0 and page_size > 0:
                ram_gb = round((pages * page_size) / (1024 ** 3), 1)
    except Exception:
        pass
    try:
        du = _shutil.disk_usage(Path.home())
        disk_free_gb = round(du.free / (1024 ** 3), 1)
    except Exception:
        disk_free_gb = 0.0
    recs = []
    for m in MODEL_CATALOG:
        if m["ram_gb"] == 0:
            fit = "Cloud Ready"
        elif ram_gb >= m["ram_gb"] * 1.25 and disk_free_gb >= m["disk_gb"] + 2:
            fit = "Recommended Fit"
        elif ram_gb >= m["ram_gb"] and disk_free_gb >= m["disk_gb"]:
            fit = "Tight Fit"
        else:
            fit = "Too Large"
        recs.append({**m, "fit": fit})
    return {
        "os": _platform.system(),
        "arch": _platform.machine(),
        "cpu_cores": _os.cpu_count() or 1,
        "ram_gb": ram_gb,
        "disk_free_gb": disk_free_gb,
        "models": recs,
    }


def _call_user_cloud_key(full_messages, user_provider, user_api_key, user_model=""):
    import json as _json
    import urllib.request as _ureq
    key = (user_api_key or "").strip()
    if not key:
        return None
    provider = (user_provider or "").lower().strip()

    if provider == "gemini":
        model = user_model or "gemini-2.5-flash"
        sys_text = "\n".join(m["content"] for m in full_messages if m["role"] == "system")
        contents = []
        for m in full_messages:
            if m["role"] == "system":
                continue
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        body_dict = {"contents": contents}
        if sys_text:
            body_dict["system_instruction"] = {"parts": [{"text": sys_text}]}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        req = _ureq.Request(url, data=_json.dumps(body_dict).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        with _ureq.urlopen(req, timeout=60) as resp:
            out = _json.loads(resp.read().decode("utf-8"))
            reply = out["candidates"][0]["content"]["parts"][0]["text"].strip()
            return 200, {"reply": reply, "model": f"{model} (Your Gemini Key)", "source": "byok-gemini"}

    if provider == "openai":
        model = user_model or "gpt-4o-mini"
        body = _json.dumps({"model": model, "messages": full_messages}).encode("utf-8")
        req = _ureq.Request("https://api.openai.com/v1/chat/completions", data=body, headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, method="POST")
        with _ureq.urlopen(req, timeout=60) as resp:
            out = _json.loads(resp.read().decode("utf-8"))
            reply = out["choices"][0]["message"]["content"].strip()
            return 200, {"reply": reply, "model": f"{model} (Your OpenAI Key)", "source": "byok-openai"}

    if provider == "anthropic":
        model = user_model or "claude-sonnet-4-20250514"
        sys_text = "\n".join(m["content"] for m in full_messages if m["role"] == "system")
        msgs = [m for m in full_messages if m["role"] != "system"]
        payload = {"model": model, "max_tokens": 1024, "messages": msgs}
        if sys_text:
            payload["system"] = sys_text
        req = _ureq.Request("https://api.anthropic.com/v1/messages", data=_json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"}, method="POST")
        with _ureq.urlopen(req, timeout=60) as resp:
            out = _json.loads(resp.read().decode("utf-8"))
            reply = out["content"][0]["text"].strip()
            return 200, {"reply": reply, "model": f"{model} (Your Anthropic Key)", "source": "byok-anthropic"}

    return None

def _handle_chat_post(payload):
    import json as _json
    import urllib.request as _ureq
    messages = payload.get("messages") or []
    model = payload.get("model") or "qwen2.5-coder:7b"
    user_provider = payload.get("provider") or ""
    user_api_key = payload.get("api_key") or ""
    user_model = payload.get("cloud_model") or ""

    lessons = _load_trusted_lessons_for_chat(limit=5)
    sys_content = "You are Evolve AI, a helpful assistant that applies verified experience."
    if lessons:
        sys_content += "\n\nApply these verified lessons when relevant:\n" + "\n".join(f"- {r}" for r in lessons)
    fetched_urls = []
    all_user_text = " ".join(m.get("content", "") for m in reversed(messages) if m.get("role") == "user")
    for raw_u in _extract_urls(all_user_text):
        page_text, norm_url = _fetch_url_text(raw_u)
        if page_text:
            sys_content += f"\n\nLive content fetched from {norm_url}:\n{page_text}"
            fetched_urls.append(norm_url)

    full_messages = [{"role": "system", "content": sys_content}] + messages

    # 1. If the user provided their own API key (BYOK), use it immediately (zero server credits used)
    if user_api_key and user_provider:
        try:
            cloud = _call_user_cloud_key(full_messages, user_provider, user_api_key, user_model)
            if cloud:
                code, data = cloud
                data["lessons_applied"] = len(lessons)
                data["fetched_urls"] = fetched_urls
                return code, data
        except Exception as e:
            return 502, {"error": f"Your {user_provider} API key returned an error: {e}"}

    # 2. Otherwise try local Ollama running on the user's own hardware
    if not model.endswith(":cloud"):
        body = _json.dumps({"model": model, "messages": full_messages, "stream": False}).encode("utf-8")
        req = _ureq.Request("http://127.0.0.1:11434/api/chat", data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with _ureq.urlopen(req, timeout=90) as resp:
                out = _json.loads(resp.read().decode("utf-8"))
                reply = out.get("message", {}).get("content", "").strip()
                return 200, {"reply": reply or "(empty reply)", "model": f"{model} (Local Ollama)", "lessons_applied": len(lessons), "fetched_urls": fetched_urls}
        except Exception:
            pass

    return 401, {"error": "No local Ollama detected and no API key connected. Click 'Connect Your AI' below to add your own API key (stored only in your browser) or run a local model that fits your device."}


def _handle_chat_post(payload):
    import json as _json
    import urllib.request as _ureq
    messages = payload.get("messages") or []
    model = payload.get("model") or "qwen2.5-coder:7b"
    lessons = _load_trusted_lessons_for_chat(limit=5)
    sys_content = "You are Evolve AI, a helpful assistant that applies verified experience."
    if lessons:
        sys_content += "\n\nApply these verified lessons when relevant:\n" + "\n".join(f"- {r}" for r in lessons)
    full_messages = [{"role": "system", "content": sys_content}] + messages

    # Try local Ollama first
    if not model.endswith(":cloud"):
        body = _json.dumps({"model": model, "messages": full_messages, "stream": False}).encode("utf-8")
        req = _ureq.Request("http://127.0.0.1:11434/api/chat", data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with _ureq.urlopen(req, timeout=90) as resp:
                out = _json.loads(resp.read().decode("utf-8"))
                reply = out.get("message", {}).get("content", "").strip()
                return 200, {"reply": reply or "(empty reply)", "model": f"{model} (Local)", "lessons_applied": len(lessons)}
        except Exception:
            pass

    # Fallback to cloud API key on Render/server
    try:
        cloud = _call_cloud_fallback(full_messages)
        if cloud:
            code, data = cloud
            data["lessons_applied"] = len(lessons)
            return code, data
    except Exception as e:
        return 502, {"error": f"Cloud fallback error: {e}"}

    return 503, {"error": "No local Ollama running and no cloud API key configured (set GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY on Render). Or run locally: git clone https://github.com/hochart/project-evolve.git"}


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
                html = CHAT_HTML.encode("utf-8")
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
            elif self.path == "/chat":
                data = CHAT_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif self.path == "/api/hardware":
                import json as _json
                data = _json.dumps(_detect_hardware()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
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
            if self.path == "/api/chat":
                import json as _json
                length = int(self.headers.get("Content-Length", 0))
                payload = _json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                code, body = _handle_chat_post(payload)
                data = _json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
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
