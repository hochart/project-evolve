(function(){
  function mountNodeShell(){
    if (!window.location.pathname.includes('/divisions')) return;
    if (document.getElementById('eaDivSidebar')) return;

    if (localStorage.getItem('evolve_theme') !== 'dark') {
      document.body.classList.add('theme-light');
    }

    const css = [
      'body.ea-shell-active { display:flex !important; min-height:100vh; margin:0 !important; padding:0 !important; background:#f8fafc; color:#0f172a; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }',
      'body:not(.theme-light).ea-shell-active { background:#020617; color:#f8fafc; }',
      '#eaDivSidebar { width:240px; flex-shrink:0; background:#f1f5f9; border-right:1px solid #e2e8f0; display:flex; flex-direction:column; justify-content:space-between; padding:16px 12px; box-sizing:border-box; position:sticky; top:0; height:100vh; }',
      'body:not(.theme-light) #eaDivSidebar { background:#0f172a; border-color:#1e293b; }',
      '#eaDivSidebar .sb-brand { font-size:16px; font-weight:800; color:#0ea5e9; text-decoration:none; padding:2px 6px 14px; display:block; }',
      '#eaDivSidebar .sb-new { display:flex; align-items:center; gap:8px; background:#ffffff; border:1px solid #cbd5e1; border-radius:10px; padding:8px 12px; font-size:13px; font-weight:600; color:#0f172a; text-decoration:none; margin-bottom:12px; }',
      'body:not(.theme-light) #eaDivSidebar .sb-new { background:#1e293b; border-color:#334155; color:#f8fafc; }',
      '#eaDivSidebar .sb-nav { display:flex; flex-direction:column; gap:4px; border-top:1px solid #e2e8f0; padding-top:12px; }',
      'body:not(.theme-light) #eaDivSidebar .sb-nav { border-color:#1e293b; }',
      '#eaDivSidebar .sb-link { display:flex; align-items:center; gap:9px; padding:8px 10px; border-radius:8px; font-size:13px; font-weight:500; color:#334155; text-decoration:none; }',
      'body:not(.theme-light) #eaDivSidebar .sb-link { color:#cbd5e1; }',
      '#eaDivSidebar .sb-link:hover, #eaDivSidebar .sb-link.active { background:#e0f2fe; color:#0369a1; }',
      'body:not(.theme-light) #eaDivSidebar .sb-link.active { background:#1e293b; color:#38bdf8; }',
      '#eaDivMainWrap { flex:1; min-width:0; display:flex; flex-direction:column; }',
      '#eaDivTopbar { height:54px; background:#ffffff; border-bottom:1px solid #e2e8f0; display:flex; align-items:center; justify-content:space-between; padding:0 20px; position:sticky; top:0; z-index:40; }',
      'body:not(.theme-light) #eaDivTopbar { background:#0f172a; border-color:#1e293b; }',
      '#eaDivTopbar .tb-left { display:flex; align-items:center; gap:10px; font-weight:700; font-size:15px; }',
      '#eaDivTopbar .tb-pill { display:inline-flex; align-items:center; gap:6px; background:#064e3b; color:#6ee7b7; font-size:11px; font-weight:600; padding:4px 10px; border-radius:999px; }',
      '#eaDivTopbar .tb-right { display:flex; align-items:center; gap:14px; font-size:12.5px; font-weight:500; }',
      '#eaDivTopbar .tb-right a { color:#475569; text-decoration:none; }',
      'body:not(.theme-light) #eaDivTopbar .tb-right a { color:#cbd5e1; }',
      '#eaDivContent { padding:20px 28px 40px; max-width:1100px; width:100%; margin:0 auto; box-sizing:border-box; }',
      '#evolveNodeHero { background:linear-gradient(135deg,#ffffff 0%,#eff6ff 100%); border:1px solid #dbeafe; border-radius:16px; padding:24px 26px; margin-bottom:18px; }',
      'body:not(.theme-light) #evolveNodeHero { background:linear-gradient(135deg,#0f172a 0%,#111827 100%); border-color:#1e293b; }',
      '#evolveNodeHero .nh-badge { display:inline-flex; padding:3px 10px; border-radius:999px; background:#dbeafe; color:#1d4ed8; font-size:11px; font-weight:600; margin-bottom:10px; }',
      '#evolveNodeHero h1 { font-size:26px; font-weight:800; margin:0 0 8px; letter-spacing:-0.02em; }',
      '#evolveNodeHero h1 span { color:#0ea5e9; }',
      '#evolveNodeHero .nh-lead { font-size:13.5px; line-height:1.5; color:#475569; margin:0 0 16px; max-width:760px; }',
      'body:not(.theme-light) #evolveNodeHero .nh-lead { color:#cbd5e1; }',
      '#evolveNodeHero .nh-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }',
      '@media (max-width:820px) { #evolveNodeHero .nh-grid { grid-template-columns:1fr; } #eaDivSidebar { display:none; } }',
      '#evolveNodeHero .nh-card { background:#ffffff; border:1px solid #e2e8f0; border-radius:12px; padding:14px; }',
      'body:not(.theme-light) #evolveNodeHero .nh-card { background:rgba(15,23,42,0.7); border-color:#334155; }',
      '#evolveNodeHero .nh-card h3 { font-size:13px; font-weight:700; margin:0 0 6px; color:#0f172a; }',
      'body:not(.theme-light) #evolveNodeHero .nh-card h3 { color:#f8fafc; }',
      '#evolveNodeHero .nh-card p { font-size:12px; line-height:1.45; margin:0; color:#64748b; }',
      'body:not(.theme-light) #evolveNodeHero .nh-card p { color:#94a3b8; }'
    ].join('\n');

    const styleEl = document.createElement('style');
    styleEl.textContent = css;
    document.head.appendChild(styleEl);

    const content = document.createElement('div');
    content.id = 'eaDivContent';
    while (document.body.firstChild) {
      content.appendChild(document.body.firstChild);
    }

    const hero = document.createElement('section');
    hero.id = 'evolveNodeHero';
    hero.innerHTML = [
      '<div class="nh-badge">Decentralized Intelligence Network</div>',
      '<h1>Your computer is a <span>Node</span>.</h1>',
      '<p class="nh-lead">Today, AI lives inside a few giant cloud data centers that rent you answers and forget everything tomorrow. An Evolve AI Node turns your own machine into a private, permanent intelligence hub that learns from experience and stays under your control.</p>',
      '<div class="nh-grid">',
      '  <div class="nh-card"><h3>What is a Node?</h3><p>A lightweight local server running on your computer. It stores your verified lessons in your own database and coordinates your 5 AI divisions locally.</p></div>',
      '  <div class="nh-card"><h3>Our Mission to Decentralize</h3><p>No single company should own or gatekeep intelligence. By running nodes on personal machines, AI belongs to the people who use and improve it.</p></div>',
      '  <div class="nh-card"><h3>How We Change AI</h3><p>We shift AI from forgetful, subscription-locked chatbots to an open, experience-owning network that remembers, respects privacy, and improves over time.</p></div>',
      '</div>'
    ].join('');
    content.insertBefore(hero, content.firstChild);

    const sidebar = document.createElement('aside');
    sidebar.id = 'eaDivSidebar';
    sidebar.innerHTML = [
      '<div>',
      '  <a href="/" class="sb-brand">Evolve AI</a>',
      '  <a href="/" class="sb-new">+ New chat</a>',
      '</div>',
      '<nav class="sb-nav">',
      '  <a href="/" class="sb-link">Chat</a>',
      '  <a href="/divisions" class="sb-link active">Node / Divisions</a>',
      '  <a href="https://github.com/hochart/project-evolve" target="_blank" class="sb-link">GitHub</a>',
      '</nav>'
    ].join('');

    const topbar = document.createElement('header');
    topbar.id = 'eaDivTopbar';
    topbar.innerHTML = [
      '<div class="tb-left"><span>Evolve <span style="color:#0ea5e9">AI</span></span><span class="tb-pill">● EVOLVE Node: Live</span></div>',
      '<div class="tb-right">',
      '  <a href="/">← Back to Chat</a>',
      '  <a href="https://github.com/hochart/project-evolve" target="_blank">GitHub</a>',
      '</div>'
    ].join('');

    const mainWrap = document.createElement('div');
    mainWrap.id = 'eaDivMainWrap';
    mainWrap.appendChild(topbar);
    mainWrap.appendChild(content);

    document.body.classList.add('ea-shell-active');
    document.body.appendChild(sidebar);
    document.body.appendChild(mainWrap);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountNodeShell);
  } else {
    mountNodeShell();
  }
})();
