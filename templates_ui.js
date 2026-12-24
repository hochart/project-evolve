(function(){
  let TEMPLATES = [];

  function loadHtmlIntoPreview(html, name){
    const iframe = document.getElementById('artifactFrame') || document.querySelector('#artifactPanel iframe');
    const panel = document.getElementById('artifactPanel');
    const empty = document.getElementById('artifactEmpty') || Array.from(document.querySelectorAll('#artifactPanel div')).find(d => (d.textContent || '').includes('Live Preview Ready'));
    const codeView = document.getElementById('artifactCode') || document.querySelector('#artifactPanel pre, #artifactPanel textarea');

    if (panel) panel.style.display = 'flex';
    if (empty) empty.style.display = 'none';
    if (iframe) {
      iframe.style.display = 'block';
      iframe.srcdoc = html;
    }
    if (codeView) {
      if ('value' in codeView) codeView.value = html;
      else codeView.textContent = html;
    }
    window.__lastTemplateName = name || '';
  }

  function injectStarterGrid(){
    const panel = document.getElementById('artifactPanel');
    if (!panel || document.getElementById('evolveTplGrid')) return;

    const target = Array.from(panel.querySelectorAll('div')).find(d =>
      (d.textContent || '').includes('Live Preview Ready') && d.children.length <= 4
    ) || panel;

    const style = document.createElement('style');
    style.textContent = [
      '#evolveTplGrid { width:100%; max-width:360px; margin:18px auto 0; padding:0 14px; box-sizing:border-box; }',
      '#evolveTplGrid .et-title { font-size:11.5px; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; color:#64748b; margin-bottom:10px; text-align:center; }',
      '#evolveTplGrid .et-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }',
      '.et-card { background:#ffffff; border:1px solid #e2e8f0; border-radius:10px; padding:10px 11px; text-align:left; cursor:pointer; transition:border-color .15s, box-shadow .15s; }',
      '.et-card:hover { border-color:#3b82f6; box-shadow:0 4px 12px rgba(37,99,235,0.08); }',
      'body:not(.theme-light) .et-card { background:#0f172a; border-color:#1e293b; color:#f8fafc; }',
      '.et-card strong { display:block; font-size:12.5px; font-weight:700; color:#0f172a; margin-bottom:2px; }',
      'body:not(.theme-light) .et-card strong { color:#f8fafc; }',
      '.et-card small { display:block; font-size:11px; color:#64748b; line-height:1.3; }'
    ].join('\n');
    document.head.appendChild(style);

    const wrap = document.createElement('div');
    wrap.id = 'evolveTplGrid';
    wrap.innerHTML = '<div class="et-title">Or start from a template</div><div class="et-grid" id="evolveTplCards"></div>';
    target.appendChild(wrap);

    const grid = document.getElementById('evolveTplCards');
    TEMPLATES.forEach(t => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'et-card';
      btn.innerHTML = '<strong>' + t.name + '</strong><small>' + t.desc + '</small>';
      btn.onclick = () => loadHtmlIntoPreview(t.html, t.name);
      grid.appendChild(btn);
    });
  }

  function autoMatchPrompt(){
    const ta = document.querySelector('textarea');
    if (!ta) return;
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && localStorage.getItem('evolve_code_mode') === '1') {
        const text = (ta.value || '').toLowerCase();
        const match = TEMPLATES.find(t => t.keywords.some(k => text.includes(k)));
        if (match) {
          setTimeout(() => loadHtmlIntoPreview(match.html, match.name), 150);
        }
      }
    }, true);
  }

  fetch('/templates.json')
    .then(r => r.json())
    .then(data => {
      TEMPLATES = Array.isArray(data) ? data : [];
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => { injectStarterGrid(); autoMatchPrompt(); });
      } else {
        injectStarterGrid();
        autoMatchPrompt();
      }
      setTimeout(injectStarterGrid, 800);
    })
    .catch(() => {});
})();
