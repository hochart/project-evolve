(function(){
  function savePrompt(text){
    const clean = (text || '').trim();
    if (clean.length < 3) return;
    fetch('/api/recall/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: clean, role: 'user' })
    }).catch(() => {});
  }

  function openRecallModal(){
    let modal = document.getElementById('evRecallModal');
    if (modal) { modal.remove(); }

    const style = document.createElement('style');
    style.id = 'evRecallStyle';
    if (!document.getElementById('evRecallStyle')) {
      style.textContent = [
        '#evRecallModal { position:fixed; inset:0; background:rgba(15,23,42,0.45); display:flex; align-items:center; justify-content:center; z-index:99999; padding:16px; }',
        '#evRecallBox { width:100%; max-width:520px; background:#fff; border:1px solid #e2e8f0; border-radius:16px; padding:18px; box-shadow:0 20px 45px rgba(0,0,0,0.18); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; color:#0f172a; }',
        'body:not(.theme-light) #evRecallBox { background:#0f172a; border-color:#1e293b; color:#f8fafc; }',
        '#evRecallInput { width:100%; padding:10px 12px; border:1px solid #cbd5e1; border-radius:10px; font-size:14px; margin:10px 0 12px; box-sizing:border-box; }',
        '#evRecallList { max-height:280px; overflow:auto; display:flex; flex-direction:column; gap:8px; }',
        '.ev-rec-item { border:1px solid #e2e8f0; border-radius:10px; padding:10px 12px; font-size:13px; background:#f8fafc; }',
        'body:not(.theme-light) .ev-rec-item { background:#1e293b; border-color:#334155; }',
        '.ev-rec-item small { display:block; font-size:11px; color:#64748b; margin-bottom:3px; }'
      ].join('\n');
      document.head.appendChild(style);
    }

    modal = document.createElement('div');
    modal.id = 'evRecallModal';
    modal.innerHTML = [
      '<div id="evRecallBox">',
      '  <div style="display:flex;justify-content:space-between;align-items:center;">',
      '    <strong>Local Recall Memory</strong>',
      '    <button type="button" id="evRecallClose" style="border:none;background:transparent;font-size:18px;cursor:pointer;color:#64748b;">×</button>',
      '  </div>',
      '  <input id="evRecallInput" placeholder="Search past prompts, people, emails (e.g. Abby)..." />',
      '  <div id="evRecallList"><div style="font-size:12.5px;color:#64748b;">Loading recent memories...</div></div>',
      '</div>'
    ].join('');
    document.body.appendChild(modal);

    document.getElementById('evRecallClose').onclick = () => modal.remove();
    modal.onclick = (e) => { if (e.target === modal) modal.remove(); };

    const list = document.getElementById('evRecallList');
    const input = document.getElementById('evRecallInput');

    function load(q){
      fetch('/api/recall/search?q=' + encodeURIComponent(q || ''))
        .then(r => r.json())
        .then(items => {
          if (!items.length) {
            list.innerHTML = '<div style="font-size:12.5px;color:#64748b;">No matching memories yet.</div>';
            return;
          }
          list.innerHTML = items.map(it =>
            '<div class="ev-rec-item"><small>' + it.ts + '</small>' +
            it.text.replace(/</g, '&lt;') + '</div>'
          ).join('');
        })
        .catch(() => {
          list.innerHTML = '<div style="font-size:12.5px;color:#ef4444;">Could not reach local recall API.</div>';
        });
    }

    load('');
    input.focus();
    input.addEventListener('input', () => load(input.value));
  }

  function hookComposer(){
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
        if (ta && ta.value) savePrompt(ta.value);
      }
    }, true);

    const topRight = document.querySelector('header .tb-right') || document.querySelector('header');
    if (topRight && !document.getElementById('evRecallBtn')) {
      const btn = document.createElement('button');
      btn.id = 'evRecallBtn';
      btn.type = 'button';
      btn.textContent = 'Recall';
      btn.style.cssText = 'border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:600;cursor:pointer;margin-left:8px;';
      btn.onclick = openRecallModal;
      topRight.appendChild(btn);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', hookComposer);
  } else {
    hookComposer();
  }
  setTimeout(hookComposer, 800);
})();
