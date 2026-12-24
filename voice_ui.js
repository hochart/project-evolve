(function(){
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  let active = false;
  let btn = null;

  function playChime(){
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(1174, ctx.currentTime + 0.08);
      gain.gain.setValueAtTime(0.06, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.22);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.24);
    } catch (e) {}
  }

  function showToast(msg){
    let t = document.getElementById('evolveVoiceToast');
    if (!t) {
      t = document.createElement('div');
      t.id = 'evolveVoiceToast';
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(window.__evToastTimer);
    window.__evToastTimer = setTimeout(() => t.classList.remove('show'), 2600);
  }

  function sendPrompt(text){
    const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
    if (!ta) return;
    ta.value = text.trim();
    ta.dispatchEvent(new Event('input', { bubbles: true }));
    setTimeout(() => {
      const sendBtn = document.querySelector('#claudePill button[type="submit"], #sendBtn, button.send-btn');
      if (sendBtn && !sendBtn.disabled) {
        sendBtn.click();
      } else {
        ta.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true }));
      }
    }, 120);
  }

  function initRecognizer(){
    if (!SpeechRec) return null;
    const r = new SpeechRec();
    r.continuous = true;
    r.interimResults = false;
    r.lang = 'en-US';

    r.onresult = (event) => {
      const last = event.results[event.results.length - 1];
      if (!last || !last[0]) return;
      const transcript = (last[0].transcript || '').trim();
      const lower = transcript.toLowerCase();

      // Match "hey evolve" and common speech-to-text variants
      const match = lower.match(/\b(?:hey|a|okay|ok)\s+(?:evolve|revolve|involved|evolved)\b[\s,.!?]*(.*)/i);
      if (match) {
        const cmd = (match[1] || '').trim();
        playChime();
        if (cmd.length > 0) {
          showToast('Heard: "' + cmd + '"');
          sendPrompt(cmd);
        } else {
          showToast('Listening... say your command');
          const ta = document.querySelector('#claudePill textarea') || document.querySelector('textarea');
          if (ta) ta.focus();
        }
      }
    };

    r.onerror = (e) => {
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
        active = false;
        updateBtn();
        showToast('Microphone permission blocked in Chrome');
      }
    };

    r.onend = () => {
      if (active) {
        try { r.start(); } catch (e) {}
      }
    };
    return r;
  }

  function updateBtn(){
    if (!btn) return;
    btn.classList.toggle('listening', active);
    btn.title = active
      ? 'Listening for "Hey Evolve" (click to stop)'
      : 'Start "Hey Evolve" hands-free voice';
    btn.innerHTML = active
      ? '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>'
      : '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>';
  }

  function mountVoiceButton(){
    const pill = document.getElementById('claudePill');
    if (!pill || document.getElementById('evolveVoiceBtn')) return;

    const style = document.createElement('style');
    style.textContent = [
      '#evolveVoiceBtn { width:34px; height:34px; border-radius:999px; border:none; background:transparent; color:#475569; display:inline-flex; align-items:center; justify-content:center; cursor:pointer; flex-shrink:0; margin-right:6px; transition:all .15s ease; }',
      '#evolveVoiceBtn:hover { background:#f1f5f9; color:#0f172a; }',
      'body:not(.theme-light) #evolveVoiceBtn { color:#cbd5e1; }',
      'body:not(.theme-light) #evolveVoiceBtn:hover { background:#1e293b; color:#fff; }',
      '#evolveVoiceBtn.listening { background:#dbeafe; color:#1d4ed8; box-shadow:0 0 0 4px rgba(59,130,246,0.2); animation:evPulse 1.6s infinite; }',
      '@keyframes evPulse { 0%,100%{box-shadow:0 0 0 3px rgba(59,130,246,0.22);} 50%{box-shadow:0 0 0 7px rgba(59,130,246,0.08);} }',
      '#evolveVoiceToast { position:fixed; bottom:86px; left:50%; transform:translateX(-50%) translateY(8px); background:#0f172a; color:#f8fafc; font-size:12.5px; font-weight:500; padding:7px 14px; border-radius:999px; opacity:0; pointer-events:none; transition:all .2s ease; z-index:99999; box-shadow:0 8px 20px rgba(0,0,0,0.18); }',
      '#evolveVoiceToast.show { opacity:1; transform:translateX(-50%) translateY(0); }'
    ].join('\n');
    document.head.appendChild(style);

    btn = document.createElement('button');
    btn.type = 'button';
    btn.id = 'evolveVoiceBtn';
    updateBtn();

    btn.onclick = () => {
      if (!SpeechRec) {
        showToast('Speech recognition requires Chrome or Edge');
        return;
      }
      if (!rec) rec = initRecognizer();
      active = !active;
      updateBtn();
      if (active) {
        try {
          rec.start();
          showToast('Hands-free ON — say "Hey Evolve..."');
        } catch (e) {}
      } else {
        try { rec.stop(); } catch (e) {}
        showToast('Hands-free voice paused');
      }
    };

    const sendBtn = pill.querySelector('button[type="submit"], #sendBtn, button:last-of-type');
    if (sendBtn && sendBtn.parentNode === pill) {
      pill.insertBefore(btn, sendBtn);
    } else {
      pill.appendChild(btn);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountVoiceButton);
  } else {
    mountVoiceButton();
  }
  setTimeout(mountVoiceButton, 800);
})();
