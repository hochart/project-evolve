(function(){
  const NAME_KEY = 'evolve_user_name';
  const SKIP_KEY = 'evolve_welcome_skipped';

  function getGreeting(){
    const h = new Date().getHours();
    if (h < 12) return 'Good morning';
    if (h < 18) return 'Good afternoon';
    return 'Good evening';
  }

  function injectStyles(){
    if (document.getElementById('evProfileStyle')) return;
    const s = document.createElement('style');
    s.id = 'evProfileStyle';
    s.textContent = [
      '#evUserGreeting { font-size:15px; font-weight:600; color:#0284c7; margin-bottom:8px; text-align:center; }',
      '#evWelcomeCard { display:flex; align-items:center; justify-content:center; flex-wrap:wrap; gap:8px; max-width:540px; margin:0 auto 14px; padding:10px 14px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:999px; font-size:13px; color:#0f172a; }',
      'body:not(.theme-light) #evWelcomeCard { background:#0f172a; border-color:#1e293b; color:#f8fafc; }',
      '#evWelcomeCard input { border:1px solid #cbd5e1; border-radius:999px; padding:5px 12px; font-size:13px; width:140px; outline:none; background:#fff; color:#0f172a; }',
      '#evWelcomeCard button.ev-save { background:#2563eb; color:#fff; border:none; border-radius:999px; padding:5px 13px; font-size:12.5px; font-weight:600; cursor:pointer; }',
      '#evWelcomeCard button.ev-skip { background:transparent; color:#64748b; border:none; font-size:12px; cursor:pointer; padding:4px 6px; }',
      '#evWelcomeCard button.ev-skip:hover { color:#0f172a; }'
    ].join('\n');
    document.head.appendChild(s);
  }

  function findHero(){
    return Array.from(document.querySelectorAll('h1')).find(el =>
      (el.textContent || '').includes("Today's AI")
    );
  }

  function render(){
    injectStyles();
    const hero = findHero();
    if (!hero) return;

    const oldGreet = document.getElementById('evUserGreeting');
    const oldCard = document.getElementById('evWelcomeCard');
    if (oldGreet) oldGreet.remove();
    if (oldCard) oldCard.remove();

    const name = (localStorage.getItem(NAME_KEY) || '').trim();
    const skipped = localStorage.getItem(SKIP_KEY) === '1';

    if (name) {
      const g = document.createElement('div');
      g.id = 'evUserGreeting';
      g.textContent = getGreeting() + ', ' + name + '.';
      hero.insertAdjacentElement('beforebegin', g);
      return;
    }

    if (!skipped) {
      const card = document.createElement('form');
      card.id = 'evWelcomeCard';
      card.innerHTML = [
        '<span><strong>Welcome to Evolve AI.</strong> What should I call you?</span>',
        '<input type="text" id="evNameInput" placeholder="First name" autocomplete="given-name" />',
        '<button type="submit" class="ev-save">Save</button>',
        '<button type="button" class="ev-skip" id="evNameSkip">Skip</button>'
      ].join('');
      hero.insertAdjacentElement('beforebegin', card);

      card.addEventListener('submit', (e) => {
        e.preventDefault();
        const val = (document.getElementById('evNameInput').value || '').trim();
        if (!val) return;
        const clean = val.charAt(0).toUpperCase() + val.slice(1);
        localStorage.setItem(NAME_KEY, clean);
        localStorage.removeItem(SKIP_KEY);
        render();
      });

      document.getElementById('evNameSkip').onclick = () => {
        localStorage.setItem(SKIP_KEY, '1');
        render();
      };
    }
  }

  function captureNameFromText(text){
    const m = (text || '').match(/\b(?:i am|i'm|my name is|call me)\s+([a-zA-Z][a-zA-Z'-]{1,24})\b/i);
    if (m && m[1]) {
      const clean = m[1].charAt(0).toUpperCase() + m[1].slice(1).toLowerCase();
      const skip = new Set(['Ready','Here','Sorry','Sure','Back','Done','New','Going','Trying','Building','Asking']);
      if (!skip.has(clean)) {
        localStorage.setItem(NAME_KEY, clean);
        localStorage.removeItem(SKIP_KEY);
        render();
      }
    }
  }


  // Inject live date/time and saved user name into every /api/chat request
  if (!window.__evProfileFetchHooked) {
    window.__evProfileFetchHooked = true;
    const _origFetch = window.fetch.bind(window);
    window.fetch = function(input, init) {
      try {
        const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
        if (url.includes('/api/chat') && !url.includes('/api/chats/') && init && typeof init.body === 'string') {
          const body = JSON.parse(init.body);
          const savedName = (localStorage.getItem(NAME_KEY) || '').trim();
          const nowStr = new Date().toLocaleString('en-US', {
            weekday: 'long', year: 'numeric', month: 'long', day: 'numeric',
            hour: '2-digit', minute: '2-digit'
          });
          const ctx = "System note: Today is " + nowStr + ". " +
                      (savedName ? ("The user's name is " + savedName + ". ") : "") +
                      "Always use this exact current date if asked.\n\nUser message: ";
          let injected = false;
          for (const k of ['message', 'prompt', 'text', 'query', 'input']) {
            if (typeof body[k] === 'string' && !body[k].includes('System note: Today is')) {
              body[k] = ctx + body[k];
              injected = true;
              break;
            }
          }
          if (!injected && Array.isArray(body.messages)) {
            body.messages.unshift({ role: 'system', content: ctx.trim() });
          }
          init = Object.assign({}, init, { body: JSON.stringify(body) });
        }
      } catch (e) {}
      return _origFetch(input, init);
    };
  }

  function init(){
    render();
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
        if (ta && ta.value) captureNameFromText(ta.value);
      }
    }, true);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
  setTimeout(init, 600);
})();
