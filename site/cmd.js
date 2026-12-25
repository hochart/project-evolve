'use strict';
/* the install line: short on the real website, the GitHub address anywhere else */
const INSTALL='curl -fsSL '+(location.protocol==='https:'&&window.EVOLVE_SHORT!==false?location.origin+'/install.sh':'https://raw.githubusercontent.com/hochart/project-evolve/main/install.sh')+' | bash';
document.querySelectorAll('[data-cmd]').forEach(c=>c.textContent=INSTALL);
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-copy]');if(!b)return;const code=b.parentNode.querySelector('code');
  const done=t=>{b.textContent=t;setTimeout(()=>b.textContent='Copy',2000)};
  const pick=()=>{getSelection().selectAllChildren(code);done('Selected')};
  navigator.clipboard?navigator.clipboard.writeText(INSTALL).then(()=>done('Copied'),pick):pick();
});
