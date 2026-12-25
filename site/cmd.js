'use strict';
/* The one-click Mac app. Put its address here when it is ready: every button then downloads it and the "coming soon" notes disappear. */
const MAC_APP='';
if(MAC_APP)document.querySelectorAll('[data-app]').forEach(a=>a.href=MAC_APP);
document.querySelectorAll('[data-soon]').forEach(x=>x.hidden=!!MAC_APP);
/* the install line: short on the real website, the GitHub address anywhere else */
const INSTALL='curl -fsSL '+(location.protocol==='https:'&&window.EVOLVE_SHORT!==false?location.origin+'/install.sh':'https://raw.githubusercontent.com/hochart/project-evolve/main/install.sh')+' | bash';
document.querySelectorAll('[data-cmd]').forEach(c=>c.textContent=INSTALL);
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-copy]');if(!b)return;const code=b.parentNode.querySelector('code');
  const done=t=>{b.textContent=t;setTimeout(()=>b.textContent='Copy',2000)};
  const pick=()=>{getSelection().selectAllChildren(code);done('Selected')};
  navigator.clipboard?navigator.clipboard.writeText(INSTALL).then(()=>done('Copied'),pick):pick();
});
