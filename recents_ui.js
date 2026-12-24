(function(){
  let activeChatId = localStorage.getItem('evolve_active_chat_id') || '';
  let allChats = [];
  let openMenu = null;

  function setChatActive(on){
    document.body.classList.toggle('ev-has-active-chat', !!on);
  }

  function closeMenu(){
    if (openMenu) {
      openMenu.remove();
      openMenu = null;
    }
  }

  function findRecentsContainer(){
    const sidebar = document.querySelector('aside') || document.body;
    const labels = Array.from(sidebar.querySelectorAll('*')).filter(el =>
      el.children.length === 0 && (el.textContent || '').trim().toUpperCase() === 'RECENTS'
    );
    if (!labels.length) return null;
    const label = labels[0];
    let wrap = document.getElementById('evRecentsList');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'evRecentsList';
      const next = label.nextElementSibling;
      if (next && (next.textContent || '').includes('No conversations yet')) {
        next.style.display = 'none';
      }
      label.insertAdjacentElement('afterend', wrap);
    }
    return wrap;
  }

  function injectStyles(){
    if (document.getElementById('evRecentsStyle')) return;
    const s = document.createElement('style');
    s.id = 'evRecentsStyle';
    s.textContent = [
      '#evLoadedThread { padding-bottom: 160px !important; margin: 16px auto 0 !important; max-width: 760px !important; width: 100% !important; box-sizing: border-box !important; }',
      'body.ev-has-active-chat h1, body.ev-has-active-chat #evUserGreeting, body.ev-has-active-chat #evWelcomeCard { display: none !important; }',
      'body.ev-has-active-chat #claudePill { position: fixed !important; bottom: 20px !important; left: calc(50% + 120px) !important; transform: translateX(-50%) !important; width: min(760px, calc(100vw - 300px)) !important; z-index: 50 !important; background: #fff !important; box-shadow: 0 8px 30px rgba(15,23,42,0.10) !important; margin: 0 !important; }',
      'body:not(.theme-light).ev-has-active-chat #claudePill { background: #0f172a !important; }',
      '@media (max-width: 900px) { body.ev-has-active-chat #claudePill { left: 50% !important; width: calc(100vw - 32px) !important; } }'
    ].join('\n');
    document.head.appendChild(s);
  }

  function showMenu(anchorBtn, chat){
    closeMenu();
    const menu = document.createElement('div');
    menu.id = 'evClaudeMenu';

    const items = [
      { label: chat.pinned ? 'Unpin' : 'Pin', kbd: 'P', action: () => postAction('/api/chats/pin', { id: chat.id }) },
      { label: 'Rename', kbd: 'R', action: () => {
        const nextTitle = prompt('Rename chat:', chat.title);
        if (nextTitle && nextTitle.trim()) postAction('/api/chats/rename', { id: chat.id, title: nextTitle.trim() });
      }},
      { label: 'Duplicate', kbd: '', action: () => postAction('/api/chats/duplicate', { id: chat.id }) },
      { label: 'Copy link', kbd: 'C', action: () => {
        const url = window.location.origin + '/?chat=' + encodeURIComponent(chat.id);
        if (navigator.clipboard) navigator.clipboard.writeText(url).catch(() => {});
      }},
      { sep: true },
      { label: 'Archive', kbd: 'A', action: () => postAction('/api/chats/archive', { id: chat.id }) },
      { label: 'Delete', kbd: '⌫', danger: true, action: () => {
        if (!confirm('Delete "' + chat.title + '"?')) return;
        postAction('/api/chats/delete', { id: chat.id }).then(() => {
          if (activeChatId === chat.id) {
            activeChatId = '';
            localStorage.removeItem('evolve_active_chat_id');
          }
        });
      }}
    ];

    items.forEach(it => {
      if (it.sep) {
        const sep = document.createElement('div');
        sep.className = 'ev-m-sep';
        menu.appendChild(sep);
        return;
      }
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'ev-m-item' + (it.danger ? ' danger' : '');
      b.innerHTML = '<span>' + it.label + '</span>' + (it.kbd ? '<span class="kbd">' + it.kbd + '</span>' : '');
      b.onclick = (e) => {
        e.stopPropagation();
        closeMenu();
        it.action();
      };
      menu.appendChild(b);
    });

    document.body.appendChild(menu);
    const rect = anchorBtn.getBoundingClientRect();
    menu.style.left = Math.min(rect.left, window.innerWidth - 224) + 'px';
    menu.style.top = Math.min(rect.bottom + 6, window.innerHeight - 280) + 'px';
    openMenu = menu;
  }

  function postAction(url, body){
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    }).then(() => loadChats());
  }

  function renderChats(list){
    const wrap = findRecentsContainer();
    if (!wrap) return;
    if (!list.length) {
      wrap.innerHTML = '<div class="ev-recents-empty">No conversations yet.</div>';
      return;
    }
    wrap.innerHTML = '';
    list.forEach(c => {
      const row = document.createElement('div');
      row.className = 'ev-chat-row' + (c.id === activeChatId ? ' active' : '');

      if (c.pinned) {
        const pin = document.createElement('span');
        pin.className = 'ev-chat-pin';
        pin.textContent = '📌';
        row.appendChild(pin);
      }

      const title = document.createElement('span');
      title.className = 'ev-chat-title';
      title.textContent = c.title;
      title.title = c.title;
      row.appendChild(title);

      if (c.mode === 'code') {
        const badge = document.createElement('span');
        badge.className = 'ev-chat-badge';
        badge.textContent = '</>';
        row.appendChild(badge);
      }

      const more = document.createElement('button');
      more.type = 'button';
      more.className = 'ev-more-btn';
      more.textContent = '···';
      more.title = 'More options';
      more.onclick = (e) => {
        e.stopPropagation();
        showMenu(more, c);
      };
      row.appendChild(more);

      row.onclick = () => {
        closeMenu();
        openChat(c.id);
      };

      wrap.appendChild(row);
    });
  }



  // Claude-style bottom-anchored chat flow
  function injectClaudeScrollStyles(){
    let s = document.getElementById('evClaudeScrollStyle');
    if (!s) {
      s = document.createElement('style');
      s.id = 'evClaudeScrollStyle';
      document.head.appendChild(s);
    }
    s.textContent = [
      '#evLoadedThread { padding-bottom: 160px !important; margin: 16px auto 0 !important; max-width: 760px !important; width: 100% !important; box-sizing: border-box !important; }',
      'body.ev-has-active-chat h1, body.ev-has-active-chat #evUserGreeting, body.ev-has-active-chat #evWelcomeCard { display: none !important; }',
      'body.ev-has-active-chat #claudePill { position: fixed !important; bottom: 20px !important; left: calc(50% + 120px) !important; transform: translateX(-50%) !important; width: min(760px, calc(100vw - 300px)) !important; z-index: 50 !important; background: #fff !important; box-shadow: 0 8px 30px rgba(15,23,42,0.10) !important; margin: 0 !important; }',
      'body:not(.theme-light).ev-has-active-chat #claudePill { background: #0f172a !important; }',
      '@media (max-width: 900px) { body.ev-has-active-chat #claudePill { left: 50% !important; width: calc(100vw - 32px) !important; } }'
    ].join('\n');
  }

  function scrollToChatBottom(smooth){
    const go = () => {
      window.scrollTo({
        top: Math.max(document.body.scrollHeight, document.documentElement.scrollHeight),
        behavior: smooth ? 'smooth' : 'auto'
      });
    };
    requestAnimationFrame(go);
    setTimeout(go, 120);
  }

  function ensureThreadBox(){
    let box = document.getElementById('evLoadedThread');
    if (box) return box;
    const main = document.querySelector('main') || document.body;
    const pill = document.querySelector('#claudePill') || document.querySelector('textarea')?.closest('div');
    box = document.createElement('div');
    box.id = 'evLoadedThread';
    box.style.cssText = 'display:none;flex-direction:column;gap:12px;max-width:760px;width:100%;margin:16px auto 18px;padding:0 16px;box-sizing:border-box;';
    if (pill && pill.parentElement) {
      pill.parentElement.insertBefore(box, pill);
    } else {
      main.appendChild(box);
    }
    return box;
  }

  function openChat(chatId){
    if (!chatId) return;
    activeChatId = chatId;
    localStorage.setItem('evolve_active_chat_id', chatId);
    renderChats(allChats);

    fetch('/api/chats/get?id=' + encodeURIComponent(chatId))
      .then(r => r.json())
      .then(chat => {
        const box = ensureThreadBox();
        const msgs = (chat && Array.isArray(chat.messages)) ? chat.messages : [];
        box.innerHTML = '';
        if (!msgs.length) {
          box.style.display = 'none';
          return;
        }
        box.style.display = 'flex';
        setChatActive(true);
        msgs.forEach(m => {
          const isUser = m.role === 'user';
          const bubble = document.createElement('div');
          bubble.style.cssText = isUser
            ? 'align-self:flex-end;max-width:78%;background:#2563eb;color:#fff;padding:10px 14px;border-radius:14px;font-size:14px;line-height:1.45;white-space:pre-wrap;'
            : 'align-self:flex-start;max-width:84%;background:#f8fafc;color:#0f172a;border:1px solid #e2e8f0;padding:12px 15px;border-radius:14px;font-size:14px;line-height:1.5;white-space:pre-wrap;';
          bubble.textContent = m.text || '';
          box.appendChild(bubble);
        });
        scrollToChatBottom(false);
        const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
        if (ta) ta.focus();
      })
      .catch(() => {});
  }

  function loadChats(q){
    fetch('/api/chats/list?q=' + encodeURIComponent(q || ''))
      .then(r => r.json())
      .then(data => {
        allChats = Array.isArray(data) ? data : [];
        renderChats(allChats);
      })
      .catch(() => {});
  }

  function recordSentPrompt(text){
    const clean = (text || '').trim();
    if (clean.length < 2) return;
    const mode = localStorage.getItem('evolve_code_mode') === '1' ? 'code' : 'chat';
    fetch('/api/chats/upsert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: activeChatId, message: clean, mode: mode })
    })
    .then(r => r.json())
    .then(res => {
      if (res && res.chat && res.chat.id) {
        activeChatId = res.chat.id;
        localStorage.setItem('evolve_active_chat_id', activeChatId);
        loadChats();
      }
    })
    .catch(() => {});
  }


  // Automatically capture Evolve AI replies from /api/chat and save to chats.db
  if (!window.__evFetchHooked) {
    window.__evFetchHooked = true;
    const origFetch = window.fetch.bind(window);
    window.fetch = async function(input, init) {
      const resp = await origFetch(input, init);
      try {
        const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
        if (url.includes('/api/chat') && !url.includes('/api/chats/')) {
          if (typeof setChatActive === 'function') { setChatActive(true); scrollToChatBottom(true); }
          const clone = resp.clone();
          clone.json().then(data => {
            const reply = (data && (data.reply || data.answer || data.response || data.content || data.text || '')).toString().trim();
            if (reply && activeChatId) {
              origFetch('/api/chats/append', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id: activeChatId, role: 'assistant', text: reply })
              }).catch(() => {});
            }
          }).catch(() => {});
        }
      } catch (e) {}
      return resp;
    };
  }

  // Ensure every conversation & reply is saved to chats.db and shown in RECENTS
  if (!window.__evSaveAllHooked) {
    window.__evSaveAllHooked = true;
    const _origFetchSave = window.fetch.bind(window);
    window.fetch = async function(input, init) {
      const url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
      const isChatPost = url.includes('/api/chat') && !url.includes('/api/chats/') && init && typeof init.body === 'string';
      let userText = '';
      if (isChatPost) {
        try {
          const parsed = JSON.parse(init.body);
          userText = (parsed.message || parsed.prompt || parsed.text || parsed.query || parsed.input || '').toString().trim();
          // Strip injected system note before saving to Recents
          if (userText.includes('User message: ')) {
            userText = userText.split('User message: ').slice(1).join('User message: ').trim();
          }
        } catch (e) {}
        if (!activeChatId) {
          activeChatId = 'chat-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6);
          localStorage.setItem('evolve_active_chat_id', activeChatId);
        }
        if (userText) {
          const shortTitle = userText.length > 36 ? userText.slice(0, 36).trim() + '...' : userText;
          _origFetchSave('/api/chats/upsert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: activeChatId, title: shortTitle, mode: 'chat', message: userText })
          }).then(() => {
            if (typeof loadChats === 'function') loadChats('');
          }).catch(() => {});
        }
      }

      const resp = await _origFetchSave(input, init);

      if (isChatPost && activeChatId) {
        try {
          const clone = resp.clone();
          clone.json().then(data => {
            const reply = (data && (data.reply || data.answer || data.response || data.content || data.text || '')).toString().trim();
            if (reply) {
              _origFetchSave('/api/chats/append', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id: activeChatId, role: 'assistant', text: reply })
              }).then(() => {
                if (typeof loadChats === 'function') loadChats('');
              }).catch(() => {});
            }
          }).catch(() => {});
        } catch (e) {}
      }
      return resp;
    };
  }

  function init(){

  // Ensure Claude-style subtle Recents "..." button & popover menu
  function ensureRecentsMenuCSS() {
    let s = document.getElementById('evRecentsMenuFix');
    if (!s) {
      s = document.createElement('style');
      s.id = 'evRecentsMenuFix';
      document.head.appendChild(s);
    }
    s.textContent = [
      'button[title*="menu"], button[aria-label*="menu"], .ev-more-btn, .ev-chat-more, .recents-more {',
      '  background: transparent !important; color: #64748b !important; border: none !important;',
      '  box-shadow: none !important; padding: 2px 6px !important; border-radius: 6px !important;',
      '  font-size: 16px !important; line-height: 1 !important; width: auto !important; min-width: 0 !important;',
      '  height: 24px !important; cursor: pointer !important;',
      '}',
      'button[title*="menu"]:hover, .ev-more-btn:hover, .ev-chat-more:hover {',
      '  background: rgba(15,23,42,0.08) !important; color: #0f172a !important;',
      '}',
      '#evChatMenu, .ev-chat-menu, .ev-popover-menu {',
      '  position: fixed !important; display: flex !important; flex-direction: column !important;',
      '  background: #ffffff !important; border: 1px solid rgba(15,23,42,0.10) !important;',
      '  border-radius: 12px !important; padding: 6px !important; min-width: 170px !important;',
      '  box-shadow: 0 10px 30px rgba(15,23,42,0.12) !important; z-index: 9999 !important;',
      '}',
      '#evChatMenu button, .ev-chat-menu button, .ev-popover-menu button {',
      '  background: transparent !important; color: #1e293b !important; border: none !important;',
      '  box-shadow: none !important; text-align: left !important; padding: 8px 10px !important;',
      '  border-radius: 8px !important; font-size: 13px !important; font-weight: 500 !important;',
      '  display: flex !important; align-items: center !important; justify-content: space-between !important;',
      '  width: 100% !important; cursor: pointer !important;',
      '}',
      '#evChatMenu button:hover, .ev-chat-menu button:hover, .ev-popover-menu button:hover {',
      '  background: #f1f5f9 !important;',
      '}'
    ].join('\n');
  }
  ensureRecentsMenuCSS();


  if (!window.__evScrollObserver) {
    window.__evScrollObserver = new MutationObserver(() => {
      if (document.body.classList.contains('ev-has-active-chat')) {
        scrollToChatBottom(true);
      }
    });
    const target = document.querySelector('main') || document.body;
    window.__evScrollObserver.observe(target, { childList: true, subtree: true });
  }

    if (window.__evRecentsInit) return;
    window.__evRecentsInit = true;
    injectStyles();
    loadChats('');
    document.addEventListener('click', closeMenu);

    document.querySelectorAll('a, button').forEach(el => {
      if ((el.textContent || '').trim().includes('New chat')) {
        el.addEventListener('click', () => {
          activeChatId = '';
          localStorage.removeItem('evolve_active_chat_id');
          const b = document.getElementById('evLoadedThread'); if (b) { b.innerHTML = ''; b.style.display = 'none'; } setChatActive(false);
        });
      }
    });

    const searchInput = Array.from(document.querySelectorAll('input')).find(i =>
      (i.placeholder || '').toLowerCase().includes('search chats')
    );
    if (searchInput) {
      searchInput.addEventListener('input', () => loadChats(searchInput.value));
    }

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeMenu();
      if (e.key === 'Enter' && !e.shiftKey) {
        const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
        if (ta && ta.value) recordSentPrompt(ta.value);
      }
    }, true);
  }

  
    // Also save when clicking the blue send button
    document.addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;
      const inPill = btn.closest('#claudePill');
      if (inPill) {
        const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
        if (ta && ta.value) recordSentPrompt(ta.value);
      }
    }, true);

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
  setTimeout(init, 700);
})();
