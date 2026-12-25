'use strict';
/* The tour: a simulation drawn by this page, with sample data. No AI runs here and nothing is sent.
   Each chapter is a small script. It runs once with a fake clock to measure its length, then for real. */
(()=>{
const stage=$('win'),scene=$('scene'),STILL=matchMedia('(prefers-reduced-motion:reduce)').matches;
const add=(p,...k)=>{p.append(...k);return p};
const box=(cls,...k)=>add(el('div',null,cls),...k);
const icon=()=>box('logo2',el('i'));
const btn=(t,c)=>el('span',t,'tb'+(c?' '+c:''));
const cafe=story=>box('mini',box('mnav',el('b','Tide Café'),el('span','Menu'),...(story?[el('span','Our story','new')]:[]),el('span','Visit')),box('mhero',el('strong',story?'Two sisters, one small oven.':'Coffee and warm bread by the harbour.'),el('span',story?'We opened in 2019 with four tables.':'Open every day from seven.')));
const proof=(title,quote,from)=>box('proofbox',el('b',title),add(el('blockquote'),el('mark',quote)),el('small',from));

/* what a chapter can do; c.wait is the only thing that takes time */
const kit=c=>({
  ...c,
  async type(e,t,ms=32){for(const x of t){e.textContent+=x;await c.wait(ms)}},
  async show(p,e,ms=500){e.classList.add('in');p.append(e);p.scrollTop=1e6;await c.wait(ms);return e},
  async click(e){c.point(e);await c.wait(750);e.classList.add('hit');await c.wait(260);e.classList.remove('hit');c.rest()},
  /* the app's main view with a message box; returns ask(question, waiting text) */
  chat(nav){
    const talk=box('talk'),typed=el('span'),send=el('i'),ask=box('askbox',typed,send);c.view(nav,talk,ask);
    return{talk,ask:async(q,busy)=>{await this.type(typed,q);await this.click(send);typed.textContent='';talk.append(el('div',q,'you'));const w=el('p',busy,'busy');talk.append(w);await c.wait(1300);w.remove()}};
  },
  page(nav,title,...k){const p=box('pg',el('h4',title),...k);c.view(nav,p);return p},
});

const CHAPTERS=[
['Download',async k=>{
  k.say('Click Download, like any other app.');
  const d=btn('Download for Mac','dark'),web=box('hello',el('h4','Private AI for you and your office.'),d);k.view(null,web);await k.wait(1100);await k.click(d);
  const p=document.createElement('progress');p.max=100;p.value=0;p.setAttribute('aria-label','Download');const f=box('file',el('b','Evolve AI'),p,el('small','Downloading'));await k.show(web,f,300);
  for(const v of[18,44,71,100]){p.value=v;await k.wait(380)}f.lastChild.textContent='Ready to open';await k.wait(700);
  k.say('Open it. Your Mac asks if you trust it, and you click Open.');await k.click(f);
  const o=btn('Open','dark');k.view(null,box('hello',box('ask2',icon(),el('b','“Install Evolve AI” is an app downloaded from the internet. Are you sure you want to open it?'),box('two2',btn('Cancel'),o))));await k.wait(1700);await k.click(o);
}],
['Accept',async k=>{
  k.say('Evolve explains in plain words what it will do. You click Accept.');
  const a=btn('Accept and start','dark'),w=box('hello',icon(),el('h4','Use Evolve on this computer?'),el('p','Your chats and files stay here. Nothing is shared unless you choose to.'),a);k.view(null,w);await k.wait(2900);await k.click(a);
  k.say('It chooses an AI that suits your computer and gets it ready. You just wait a few minutes.');
  const p=document.createElement('progress');p.max=100;p.value=0;p.setAttribute('aria-label','Getting ready');const s=el('small','Choosing the right AI for this computer');k.view(null,box('hello',icon(),el('h4','Getting ready'),p,s));await k.wait(1100);s.textContent='Downloading your AI. This happens only once.';
  for(const v of[12,33,58,80,100]){p.value=v;await k.wait(480)}s.textContent='Checking that everything works';await k.wait(900);
  k.say('That’s it. You can start asking.');k.view(null,box('hello',icon(),el('h4','Welcome, you are all set. Enjoy Evolve AI'),btn('Start using Evolve','dark')));await k.wait(2300);
}],
['Chat',async k=>{
  k.say('Ask for anything you would write or look up. With an installed model, it is answered on your computer.');
  const c=k.chat('New task');await k.wait(500);await c.ask('Write a short reply: we can move the meeting to Thursday at 3.','Writing');
  await k.show(c.talk,el('p','Hello Daniel,'),350);await k.show(c.talk,el('p','Thank you for letting me know. Thursday at 3 pm works well for us. I look forward to seeing you then.'),350);await k.show(c.talk,el('p','Kind regards, Marie'),2600);
}],
['Documents',async k=>{
  k.say('Choose a folder. Evolve reads the files, and they stay where they are.');
  const a=btn('Choose a folder','dark'),p=k.page('Documents','Documents',a);await k.wait(500);await k.click(a);const r=box('mr',box('',el('b','Contracts'),el('small','Reading 12 files')));await k.show(p,r,1200);r.firstChild.lastChild.textContent='12 files, ready to ask';await k.wait(1000);
  k.say('Then ask, and see which file the answer came from.');const c=k.chat('Documents');await c.ask('When does the cleaning contract end?','Looking in your documents');
  await k.show(c.talk,el('p','The cleaning contract ends on 30 June 2027. [1]'),500);await k.show(c.talk,box('proofbox',el('b','From your documents'),el('small','[1] Cleaning contract.pdf, page 3')),2500);
}],
['Intra Source',async k=>{
  k.say('For answers that must be right, add a source and approve it first.');
  const ap=btn('Approve','dark'),r=box('mr',box('',el('b','Office lease'),el('small','Waiting for your approval')),ap);k.page('Intra Source','Intra Source',r);await k.wait(1100);await k.click(ap);ap.remove();r.firstChild.lastChild.textContent='Approved by Marie, valid until 4 Dec 2027';await k.wait(1300);
  k.say('Evolve answers from approved sources only, and marks the exact words.');const c=k.chat('Intra Source');await c.ask('Can we end the lease after one year?','Looking in your approved sources');
  await k.show(c.talk,el('p','Either party can end the lease early after the first 18 months by giving three months’ written notice. [1]'),500);await k.show(c.talk,proof('Exact words from your approved sources','Either party may end this lease early after the first 18 months by giving three months’ written notice.','[1] Office lease. Approved by Marie.'),3200);
  k.say('If your sources don’t say it, Evolve tells you.');c.talk.replaceChildren();await c.ask('Is parking included?','Looking in your approved sources');await k.show(c.talk,el('p','I couldn’t find that in your approved sources, so I won’t guess.'),2600);
}],
['Websites',async k=>{
  k.say('Describe your business and Evolve builds a website. Then say what to change.');
  const c=k.chat('Websites');c.talk.append(cafe(false));await k.wait(1200);await c.ask('Add a page called Our story','Changing your website');c.talk.firstChild.remove();const n=cafe(true);n.classList.add('in');c.talk.prepend(n);await k.wait(500);await k.show(c.talk,el('p','Done. “Our story” is in the menu.'),2300);
}],
['Lessons',async k=>{
  k.say('When Evolve writes code, it can test its work and correct its own mistakes.');
  const p=k.page('Lessons','Format a customer name');await k.wait(500);await k.show(p,el('div','First try: O’brien','lx bad'),1300);await k.show(p,el('div','Second try: O’Brien','lx good'),1300);
  k.say('It keeps the fix that passed the test, and uses it next time.');await k.show(p,box('mr',box('',el('b','Lesson saved: names with an apostrophe'),el('small','Test passed on this computer'))),2700);
}],
['About you',async k=>{
  k.say('Tell Evolve what to remember, so you don’t repeat yourself. You can change or delete it at any time.');
  const f=box('fld',el('span')),b=btn('Remember','dark'),p=k.page('About you','About you',f,b);await k.wait(400);await k.type(f.firstChild,'I run a small law firm in Hong Kong.');await k.click(b);f.firstChild.textContent='';await k.show(p,box('mr',box('',el('b','I run a small law firm in Hong Kong.'),el('small','Saved on this computer'))),2700);
}],
['Team',async k=>{
  k.say('Connect the computers in your office. Give a colleague a code that works once.');
  const p=k.page('Team','Team');await k.wait(300);await k.show(p,box('big',el('small','Team code'),el('b','K7PM-4QXD-9TRW-2HNB')),2300);
  k.say('Both screens show the same number. Compare them, then approve.');p.lastChild.remove();const ok=btn('The numbers match, approve','dark');await k.show(p,box('big',el('small','Tom wants to join'),el('b','938 135'),ok),1500);await k.click(ok);
  k.say('Now everyone gets the same approved answers.');p.lastChild.remove();await k.show(p,box('mr',box('',el('b','Tom'),el('small','Connected')),el('span','In the team','good')),600);await k.show(p,box('mr',box('',el('b','What are our opening hours?'),el('small','Approved by Marie, shared with 2 computers'))),2700);
}],
['This computer',async k=>{
  k.say('See how your computer is doing, explained in everyday words.');
  const bar=(t,v)=>{const m=document.createElement('progress');m.max=100;m.value=v;m.setAttribute('aria-label',t);return box('bar3',el('b',t),m,el('span',v+'%'))},p=k.page('This computer','This computer',bar('CPU',12),bar('Memory',64),bar('Disk',38));await k.wait(1600);await k.click(p.children[2]);p.children[2].after(el('p','Memory is like your desk. The more you leave open on it, the less room there is to work.','in tip'));await k.wait(2900);
  k.say('Ready to try it? You don’t need an account.');await k.wait(2600);
}],
];

/* the player */
let clock=0,on=false,at=-1,token=0,last=0,waiters=[],cur=0;
const nop={say(){},view(){},point(){},rest(){}};
const LEN=CHAPTERS.map(()=>1);
const measure=async i=>{let t=0;await CHAPTERS[i][1](kit({...nop,wait:async ms=>{t+=ms}}));LEN[i]=t};
const SIDE=['New task','Documents','Intra Source','Lessons','Websites','About you','Team','This computer'];
const side=stage.querySelector('.side');side.append(el('b','Evolve AI'),...SIDE.map(t=>el('i',t)),el('em','Node active'));
const hand=el('div',null,'hand');stage.append(hand);
const live=my=>({
  say(t){if(my===token)$('cap').textContent=t},
  view(nav,...k){if(my!==token)return;stage.classList.toggle('bare',!nav);side.querySelectorAll('i').forEach(x=>x.classList.toggle('on',x.textContent===nav));scene.replaceChildren(...k);hand.classList.remove('on')},
  point(e){if(my!==token||STILL)return;const a=e.getBoundingClientRect(),b=stage.getBoundingClientRect();hand.style.transform=`translate(${a.left-b.left+Math.min(a.width*.6,a.width-6)}px,${a.top-b.top+a.height*.6}px)`;hand.classList.add('on')},
  rest(){if(my===token)hand.classList.remove('on')},
  wait:ms=>STILL?Promise.resolve():new Promise((ok,no)=>waiters.push({my,due:clock+ms,ok,no})),
});
function tick(now){
  if(on){clock+=Math.min(now-last,100);cur+=Math.min(now-last,100);
    const due=waiters.filter(w=>w.my!==token||w.due<=clock);waiters=waiters.filter(w=>!due.includes(w));due.sort((a,b)=>a.due-b.due).forEach(w=>w.my===token?w.ok():w.no('stop'));
    paint()}
  last=now;requestAnimationFrame(tick);
}
const fmt=ms=>{const s=Math.round(ms/1000);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
function paint(){
  [...$('chapters').children].forEach((b,i)=>{b.querySelector('i').style.width=(i<at?100:i===at?Math.min(100,cur/LEN[i]*100):0)+'%'});
  $('time').textContent=fmt(LEN.slice(0,Math.max(at,0)).reduce((a,b)=>a+b,0)+Math.min(cur,LEN[Math.max(at,0)]))+' of '+fmt(LEN.reduce((a,b)=>a+b,0));
}
function state(){$('play').textContent=on?'Pause':at<0?'Play':'Continue';$('poster').hidden=at>=0}
async function open(i,run=true){
  const my=++token;at=i;cur=0;on=run;waiters.forEach(w=>w.no('stop'));waiters=[];state();
  [...$('chapters').children].forEach((b,n)=>b.setAttribute('aria-current',String(n===i)));
  const b=$('chapters').children[i];$('chapters').scrollTo({left:b.offsetLeft-$('chapters').clientWidth/2+b.offsetWidth/2,behavior:STILL?'auto':'smooth'});paint();
  try{await CHAPTERS[i][1](kit(live(my)))}catch(e){if(e!=='stop')throw e;return}
  if(my!==token)return;cur=LEN[i];paint();
  if(STILL||i===CHAPTERS.length-1){on=false;$('play').textContent=i===CHAPTERS.length-1?'Play again':'Next';return}
  open(i+1);
}
CHAPTERS.forEach(([t],i)=>{const b=el('button',null),s=el('span',t);b.type='button';b.append(s,box('trk',el('i')));b.onclick=()=>open(i);$('chapters').append(b)});
$('play').onclick=()=>{const l=$('play').textContent;if(l==='Play'||l==='Play again')return open(0);if(l==='Next')return open(at+1);on=!on;state()};
$('start').onclick=()=>open(0);
addEventListener('visibilitychange',()=>{if(document.hidden&&on){on=false;state()}});
new IntersectionObserver(([e])=>{if(!e.isIntersecting&&on){on=false;state()}}).observe(stage);
/* the still picture before it starts: the end of an Intra Source answer */
{const t=box('talk',el('div','Can we end the lease after one year?','you'),el('p','Either party can end the lease early after the first 18 months by giving three months’ written notice. [1]'),proof('Exact words from your approved sources','Either party may end this lease early after the first 18 months by giving three months’ written notice.','[1] Office lease. Approved by Marie.'));
 live(token).view('Intra Source',t,box('askbox',el('span'),el('i')))}
Promise.all(CHAPTERS.map((_,i)=>measure(i))).then(()=>{$('len').textContent=Math.round(LEN.reduce((a,b)=>a+b,0)/1000/10)*10+' seconds';paint()});
window.TOUR={open,LEN,CHAPTERS};requestAnimationFrame(t=>{last=t;tick(t)});
})();
