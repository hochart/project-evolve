'use strict';
/* Worries about AI and Evolve's answer to each, typed at reading speed. The full list is in the page for screen readers and search engines. */
(()=>{
const list=[...document.querySelectorAll('#worries li')].map(li=>({topic:li.dataset.t,ask:li.children[0].textContent,tell:li.children[1].textContent}));
const STILL=matchMedia('(prefers-reduced-motion:reduce)').matches,ask=$('ask'),tell=$('tell'),pause=$('whyPause');
/* about 24 letters a second, close to a relaxed reading pace; then time to take it in */
const TYPE=42,GAP=650,rest=t=>1500+t.length*22;
const len=x=>x.ask.length*TYPE+GAP+x.tell.length*TYPE+rest(x.tell);
let at=0,t=0,on=false,held=false,seen=false,last=0;
list.forEach((x,i)=>{const b=el('button'),k=el('div',null,'trk');b.type='button';b.append(el('span',x.topic),k);k.append(el('i'));b.onclick=()=>{show(i);if(held){t=len(x)-1;draw()}};$('topics').append(b)});
function draw(){
  const x=list[at],a=STILL?1e6:Math.floor(t/TYPE),b=STILL?1e6:Math.floor((t-x.ask.length*TYPE-GAP)/TYPE);
  ask.firstChild.textContent=x.ask.slice(0,a);tell.firstChild.textContent=x.tell.slice(0,Math.max(0,b));
  ask.classList.toggle('typing',b<0);tell.classList.toggle('typing',b>=0);
  [...$('topics').children].forEach((n,i)=>{n.setAttribute('aria-current',String(i===at));n.querySelector('i').style.width=(i<at?100:i===at?STILL?100:Math.min(100,t/len(x)*100):0)+'%'});
}
function show(i){at=i;t=0;const b=$('topics').children[i];$('topics').scrollTo({left:b.offsetLeft-$('topics').clientWidth/2+b.offsetWidth/2,behavior:STILL?'auto':'smooth'});draw()}
function tick(now){
  if(on&&!held&&!document.hidden){t+=Math.min(now-last,100);if(t>=len(list[at]))show((at+1)%list.length);else draw()}
  last=now;requestAnimationFrame(tick);
}
pause.onclick=()=>{held=!held;pause.textContent=held?'Continue':'Pause'};
/* keep the page still: reserve room for the longest text at this width */
function room(){const p=$('typed');p.style.minHeight='0';let h=0;const k=[ask.firstChild.textContent,tell.firstChild.textContent];list.forEach(x=>{ask.firstChild.textContent=x.ask;tell.firstChild.textContent=x.tell;h=Math.max(h,p.offsetHeight)});ask.firstChild.textContent=k[0];tell.firstChild.textContent=k[1];p.style.minHeight=h+'px'}
addEventListener('resize',()=>{room();draw()});
room();draw();
if(STILL)pause.hidden=true;else{new IntersectionObserver(([e])=>{on=e.isIntersecting},{threshold:.35}).observe($('typed'));requestAnimationFrame(n=>{last=n;tick(n)})}
window.WHY={list,len,show};
})();
