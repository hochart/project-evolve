'use strict';
const $=id=>document.getElementById(id);
const STEPS={
  mac:[['Get three free tools','Install each one you don’t have yet.',0,[['Ollama, which runs the AI models','https://ollama.com/download'],['Python 3.10 or newer','https://www.python.org/downloads/'],['Git: paste xcode-select --install in Terminal. If your Mac says it is already installed, that is fine.']]],['Open Terminal','Press Command and Space together, type Terminal, then press Enter.'],['Paste this line and press Enter','',1],['Open Evolve AI','It opens by itself when the install ends. Next time, use its icon. It then helps you choose a model and turn on your node.']],
  linux:[['Get three free tools','Install each one you don’t have yet.',0,[['Ollama, which runs the AI models','https://ollama.com/download'],['Python 3.10 or newer, from your package manager'],['Git, from your package manager']]],['Open a terminal',''],['Paste this line and press Enter','',1],['Open Evolve AI','It is in your app menu. It then helps you choose a model and turn on your node.']],
};
const NOTES={mac:'If something is missing, the installer tells you what to do. Run the same line again afterwards.',win:"Windows isn't ready yet.",phone:"A phone can't run Evolve by itself. Open this page on a computer and install it there."};
function os(k){
  document.querySelectorAll('[data-os]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.os===k)));
  $('do').replaceChildren(...(STEPS[k]||[]).map(([t,p,cmd,list])=>{
    const li=document.createElement('li'),d=document.createElement('div'),h=document.createElement('h3');h.textContent=t;d.append(h);
    if(p){const x=document.createElement('p');x.textContent=p;d.append(x)}
    if(cmd){const c=document.createElement('div'),code=document.createElement('code'),b=document.createElement('button');c.className='cmd';code.textContent=INSTALL;b.type='button';b.dataset.copy='';b.textContent='Copy';c.append(code,b);d.append(c)}
    if(list){const u=document.createElement('ul');list.forEach(([x,href])=>{const i=document.createElement('li');if(href){const a=document.createElement('a');a.href=href;a.rel='noopener';a.textContent=x;i.append(a)}else i.textContent=x;u.append(i)});d.append(u)}
    li.append(d);return li}));
  $('note').hidden=!NOTES[k];$('note').textContent=NOTES[k]||'';
}
document.querySelectorAll('[data-os]').forEach(b=>b.onclick=()=>os(b.dataset.os));
const ua=navigator.userAgent;
os(/Android|iPhone|iPad|Mobile/i.test(ua)?'phone':/Windows/i.test(ua)?'win':/Linux/i.test(ua)?'linux':'mac');
