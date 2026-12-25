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

const PATHS={home:'M4 11l8-7 8 7M6 9.5V20h4.5v-5.5h3V20H18V9.5',plus:'M12 5v14M5 12h14',search:'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4',folder:'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',shield:'M12 3l7 3v5c0 4.6-3 8-7 10-4-2-7-5.4-7-10V6zM9 12l2.2 2.2L15.2 10',user:'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4.5 20a7.5 7.5 0 0 1 15 0',book:'M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11',flask:'M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9',grid:'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',net:'M12 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM5 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM19 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM11 8l-5 8M13 8l5 8M7 18h10',cpu:'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4',brain:'M12 6.5A3 3 0 0 0 6.4 5a3 3 0 0 0-2 4.6 3.2 3.2 0 0 0 .3 5.2A3 3 0 0 0 9 18.9 2.7 2.7 0 0 0 12 17zM12 6.5A3 3 0 0 1 17.6 5a3 3 0 0 1 2 4.6 3.2 3.2 0 0 1-.3 5.2A3 3 0 0 1 15 18.9 2.7 2.7 0 0 1 12 17zM12 6.5V17',info:'M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM12 11v5M12 7.6v.4',check:'M5 12l5 5 9-10'};
const pic=n=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg'),p=document.createElementNS(s.namespaceURI,'path');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');p.setAttribute('d',PATHS[n]);s.append(p);return s};
const bar=(label,v)=>{const p=document.createElement('progress');p.max=100;p.value=v;p.setAttribute('aria-label',label);return p};
const line=(title,sub,...k)=>box('mr',box('',el('b',title),el('small',sub)),...k);
/* opened from inside Evolve: people already have it, so the tour starts with the app itself */
const INSIDE=!!document.body.dataset.inside,BRAIN='Gemma 4 12B';

/* what a chapter can do; c.wait is the only thing that takes time */
const kit=o=>{
  /* a caption stays long enough to read, about three words a second, before the next one replaces it */
  let shown=0,need=0;const wait=async ms=>{await o.wait(ms);shown+=ms},hold=async()=>{if(shown<need)await wait(need-shown)};
  const c={...o,wait,hold,async say(t){await hold();o.say(t);shown=0;need=900+t.split(' ').length*330}};
  return {
  ...c,
  async type(e,t,ms=30){for(const x of t){e.textContent+=x;await c.wait(ms)}},
  async show(p,e,ms=500){e.classList.add('in');p.append(e);p.scrollTop=1e6;await c.wait(ms);return e},
  async click(e){c.point(e);await c.wait(700);e.classList.add('hit');await c.wait(240);e.classList.remove('hit');c.rest()},
  /* the app's main view with a message box; returns ask(question, waiting text) */
  chat(nav,mode='Chat'){
    const talk=box('talk'),typed=el('span'),send=el('i'),ask=box('askbox',typed,send),modes=box('modes',...['Chat','Code','Documents','Intra Source'].map(t=>el('span',t,t===mode?'on':'')),el('em',BRAIN));c.view(nav,talk,ask,modes);
    return{talk,modes,ask:async(q,busy)=>{await this.type(typed,q);await this.click(send);typed.textContent='';talk.append(el('div',q,'you'));const w=el('p',busy,'busy');talk.append(w);await c.wait(1100);w.remove()}};
  },
  page(nav,title,...k){const p=box('pg',el('h4',title),...k);c.view(nav,p);return p},
}};
const play=async(i,k)=>{await CHAPTERS[i][1](k);await k.hold()};

const START=[
['Download',async k=>{
  await k.say('Click Download, like any other app.');
  const d=btn('Download for Mac','dark'),web=box('hello',el('h4','Private AI for you and your office.'),d);k.view(null,web);await k.wait(1000);await k.click(d);
  const p=bar('Download',0),f=box('file',el('b','Evolve AI'),p,el('small','Downloading'));await k.show(web,f,300);
  for(const v of[18,44,71,100]){p.value=v;await k.wait(340)}f.lastChild.textContent='Ready to open';await k.wait(600);
  await k.say('Open it. Your Mac asks if you trust it, and you click Open.');await k.click(f);
  const o=btn('Open','dark');k.view(null,box('hello',box('ask2',icon(),el('b','“Install Evolve AI” is an app downloaded from the internet. Are you sure you want to open it?'),box('two2',btn('Cancel'),o))));await k.wait(1500);await k.click(o);
}],
['Accept',async k=>{
  await k.say('Evolve explains in plain words what it will do. You click Accept.');
  const a=btn('Accept and start','dark'),w=box('hello',icon(),el('h4','Use Evolve on this computer?'),el('p','Your chats and files stay on this computer unless you choose otherwise.'),a);k.view(null,w);await k.wait(2600);await k.click(a);
  await k.say('It downloads a free AI model that suits your computer. You just wait a few minutes.');
  const p=bar('Getting ready',0),s=el('small','Downloading. This happens only once.');k.view(null,box('hello',icon(),el('h4','Getting Evolve ready'),p,s));
  for(const v of[12,33,58,80,100]){p.value=v;await k.wait(460)}s.textContent='Checking that it answers';await k.wait(900);
  await k.say('That’s it. You can start asking.');k.view(null,box('hello',icon(),el('h4','Welcome, you are all set. Enjoy Evolve AI'),btn('Start using Evolve','dark')));await k.wait(2100);
}],
];
const APP=[
['The menu',async k=>{
  await k.say('Everything is in one menu. Click a name to open it.');
  k.view('New task',box('hello',el('h4','What should we build, Marie?'),box('sugs',el('span','Write a polite reply to a customer who asks for a refund'),el('span','Build a website for my business'),el('span','Explain notice period in a lease, in plain words'))));await k.wait(600);
  for(const n of['Home','Documents','Intra Source','Websites','Team']){k.mark(n);await k.wait(420)}k.mark('New task');await k.wait(500);
  await k.say('Not sure what something does? The small i beside each name explains it.');await k.click(k.info('Documents'));
  const t=k.tell('Documents','Ask questions about your own files. Evolve shows which file each answer came from.');await k.wait(3000);t.remove();
}],
['Your brain',async k=>{
  await k.say('The brain is the AI model that answers you. Tell Evolve about your work and it suggests one.');
  const c=box('talk'),t=el('span'),send=el('i');k.view('Brain Selection',c,box('askbox',t,send));await k.show(c,el('p','Hi Marie. What will you use me for most?'),700);
  const w=btn('My documents');await k.show(c,box('chips',btn('Emails and writing'),w,btn('Numbers and dates'),btn('Translation'),btn('Code'),btn('A bit of everything')),1200);await k.click(w);c.append(el('div','My documents','you'));await k.wait(500);
  await k.show(c,el('p',`For answering from documents, I suggest ${BRAIN}. It did best in our own test for this, and it runs well on this computer.`),600);const u=btn('Use this','dark'),r=line(BRAIN,'8 GB, tested by us',u);await k.show(c,r,1500);await k.click(u);u.replaceWith(el('span','In use','good'));await k.wait(1000);
  await k.say('Curious? Search hundreds of other free models, and see which ones fit your computer.');const q=box('fld',el('span')),l=k.page('Brain Selection','All free models',q);await k.type(q.firstChild,'granite');await k.show(l,line('granite4.2 3b','2.2 GB, general use',el('span','Runs well','good')),350);await k.show(l,line('granite4.2 30b','18 GB, general use',el('span','Not enough memory','no')),2300);
}],
['Chat',async k=>{
  await k.say('Ask for anything you would write or look up. With an installed model, it is answered on your computer.');
  const c=k.chat('New task');await k.wait(400);await c.ask('Write a short reply: we can move the meeting to Thursday at 3.','Writing');
  await k.show(c.talk,el('p','Hello Daniel,'),300);await k.show(c.talk,el('p','Thank you for letting me know. Thursday at 3 pm works well for us. I look forward to seeing you then.'),300);await k.show(c.talk,el('p','Kind regards, Marie'),2300);
}],
['Numbers',async k=>{
  await k.say('Small AI models are bad at sums. So Evolve gives them a calculator, and shows you the working.');
  const c=k.chat('New task');await k.wait(400);await c.ask('A bill is 240, plus 10% service, then 9% tax. What do we pay?','Working it out');
  await k.show(c.talk,el('p','You pay 287.76 in total.'),700);await k.show(c.talk,box('proofbox',el('b','Worked out by a calculator'),el('p','240 × (1 + 10%) × (1 + 9%) = 287.76')),3000);
}],
['Better brain',async k=>{
  await k.say('If another brain is better for what you ask, Evolve tells you. You decide.');
  const c=k.chat('New task');c.modes.lastChild.textContent='Qwen 2.5 Coder 7B';await k.wait(300);await c.ask('Write a script that renames my photos by date','Writing');await k.show(c.talk,el('p','Here is a script that renames them.'),700);
  const u=btn('Use it and ask again','dark');await k.show(c.talk,box('card2',el('p',`For code, ${BRAIN} should do better on this computer. In our own test it got 10 of 10 right.`),box('chips',u,btn('No thanks'))),2300);await k.click(u);c.modes.lastChild.textContent=BRAIN;await k.wait(1500);
}],
['Search',async k=>{
  await k.say('Your past tasks are kept on this computer. Find one by any word you remember.');
  const f=box('fld',el('span')),p=k.page('Search','Search your tasks',f);await k.wait(300);await k.type(f.firstChild,'lease',70);await k.wait(300);await k.show(p,line('Questions about the office lease','Yesterday'),350);await k.show(p,line('Letter to the landlord','12 December'),2300);
}],
['Documents',async k=>{
  await k.say('Choose a folder. Evolve reads the files, and they stay where they are.');
  const a=btn('Choose a folder','dark'),p=k.page('Documents','Documents',a);await k.wait(400);await k.click(a);const r=line('Contracts','Reading 12 files');await k.show(p,r,1100);r.firstChild.lastChild.textContent='12 files, ready to ask';await k.wait(900);
  await k.say('Then ask, and see which file the answer came from.');const c=k.chat('Documents','Documents');await c.ask('When does the cleaning contract end?','Looking in your documents');
  await k.show(c.talk,el('p','The cleaning contract ends on 30 June 2027. [1]'),500);await k.show(c.talk,box('proofbox',el('b','From your documents'),el('small','[1] Cleaning contract.pdf, page 3')),2400);
}],
['Intra Source',async k=>{
  await k.say('For answers that must be right, add a source and approve it first.');
  const ap=btn('Approve','dark'),r=line('Office lease','Waiting for your approval',ap);k.page('Intra Source','Intra Source',r);await k.wait(1000);await k.click(ap);ap.remove();r.firstChild.lastChild.textContent='Approved by Marie, valid until 4 Dec 2027';await k.wait(1200);
  await k.say('Evolve answers from approved sources only, and marks the exact words.');const c=k.chat('Intra Source','Intra Source');await c.ask('Can we end the lease after one year?','Looking in your approved sources');
  await k.show(c.talk,el('p','Either party can end the lease early after the first 18 months by giving three months’ written notice. [1]'),500);await k.show(c.talk,proof('Exact words from your approved sources','Either party may end this lease early after the first 18 months by giving three months’ written notice.','[1] Office lease. Approved by Marie.'),3000);
  await k.say('If your sources don’t say it, Evolve tells you.');c.talk.replaceChildren();await c.ask('Is parking included?','Looking in your approved sources');await k.show(c.talk,el('p','I couldn’t find that in your approved sources, so I won’t guess.'),2400);
}],
['About you',async k=>{
  await k.say('Tell Evolve what to remember, so you don’t repeat yourself. You can change or delete it at any time.');
  const f=box('fld',el('span')),b=btn('Remember','dark'),p=k.page('About you','About you',f,b);await k.wait(300);await k.type(f.firstChild,'I run a small law firm in Hong Kong.');await k.click(b);f.firstChild.textContent='';await k.show(p,line('I run a small law firm in Hong Kong.','Saved on this computer',btn('Change'),btn('Delete')),2600);
}],
['Lessons',async k=>{
  await k.say('When Evolve writes code, it can test its work and correct its own mistakes.');
  const p=k.page('Lessons','Format a customer name');await k.wait(400);await k.show(p,el('div','First try: O’brien','lx bad'),1200);await k.show(p,el('div','Second try: O’Brien','lx good'),1200);
  await k.say('It keeps the fix that passed the test, and uses it next time.');await k.show(p,line('Lesson saved: names with an apostrophe','Test passed on this computer'),2500);
}],
['Evolve loop',async k=>{
  await k.say('For programmers: give a task and a test. Evolve tries up to three times until the test passes.');
  const go=btn('Run loop','dark'),p=k.page('Evolve loop','Evolve loop',line('Task','Turn a title into a web address'),line('Test','“Hello World” must become “hello-world”'),go);await k.wait(1500);await k.click(go);await k.show(p,el('div','Attempt 1: test failed','lx bad'),900);await k.show(p,el('div','Attempt 2: test passed','lx good'),2400);
}],
['Websites',async k=>{
  await k.say('Describe your business and Evolve builds a website. Then say what to change.');
  const c=k.chat('Websites');c.modes.remove();c.talk.append(cafe(false));await k.wait(1100);await c.ask('Add a page called Our story','Changing your website');c.talk.firstChild.remove();const n=cafe(true);n.classList.add('in');c.talk.prepend(n);await k.wait(500);await k.show(c.talk,el('p','Done. “Our story” is in the menu. Download it and put it online anywhere.'),2500);
}],
['Team',async k=>{
  await k.say('Connect the computers in your office. Give a colleague a code that works once.');
  const p=k.page('Team','Team');await k.wait(300);await k.show(p,box('big',el('small','Team code'),el('b','K7PM-4QXD-9TRW-2HNB')),2100);
  await k.say('Both screens show the same number. Compare them, then approve.');p.lastChild.remove();const ok=btn('The numbers match, approve','dark');await k.show(p,box('big',el('small','Tom wants to join'),el('b','938 135'),ok),1400);await k.click(ok);
  await k.say('Now everyone gets the same approved answers.');p.lastChild.remove();await k.show(p,line('Tom','Connected',el('span','In the team','good')),600);await k.show(p,line('What are our opening hours?','Approved by Marie, shared with 2 computers'),2500);
}],
['This computer',async k=>{
  await k.say('See how your computer is doing, explained in everyday words.');
  const row=(t,v)=>box('bar3',el('b',t),bar(t,v),el('span',v+'%')),p=k.page('This computer','This computer',row('CPU',12),row('Memory',64),row('Disk',38));await k.wait(1400);await k.click(p.children[2]);p.children[2].after(el('p','Memory is like your desk. The more you leave open on it, the less room there is to work.','in tip'));await k.wait(2900);
}],
['Your profile',async k=>{
  await k.say('Your name opens your profile, the screen lock and the settings.');
  await k.click(k.user());const p=k.page('Marie','Marie',el('small','Kept on this computer. There is no online account.'),line('What Evolve remembers about you','1 thing',btn('Open')),line('Brain',BRAIN,btn('Change')));const lock=btn('Turn on'),r=line('Screen lock','Off',lock);p.append(r,line('Team','Our office, you are the admin',btn('Open')));await k.wait(2200);
  await k.say('Lock the screen when you leave your desk.');await k.click(lock);lock.remove();r.firstChild.lastChild.textContent='On. Evolve locks after 15 minutes without activity.';await k.wait(2200);
}],
['Offline',async k=>{
  await k.say('No internet? With an installed model, Evolve keeps answering.');
  const c=k.chat('New task');c.talk.append(el('div','This computer is offline','off'));await k.wait(700);await c.ask('Say “the office is closed on Monday” in French','Writing');await k.show(c.talk,el('p','Le bureau est fermé lundi.'),2300);
  await k.say(INSIDE?'Your turn. Click Start a task to try it yourself.':'Ready to try it? You don’t need an account.');await k.wait(2600);
}],
];
const CHAPTERS=INSIDE?APP:[...START,...APP];

/* the player */
let clock=0,on=false,at=-1,token=0,last=0,waiters=[],cur=0;
const nop={say(){},view(){},point(){},rest(){},mark(){},info:()=>el('i'),user:()=>el('i'),tell:()=>el('i')};
const LEN=CHAPTERS.map(()=>1);
const measure=async i=>{let t=0;await play(i,kit({...nop,wait:async ms=>{t+=ms}}));LEN[i]=t};
const SIDE=[['home','Home'],['plus','New task'],['search','Search'],['folder','Documents'],['shield','Intra Source'],['user','About you'],['book','Lessons'],['flask','Evolve loop'],['grid','Websites'],['net','Team'],['cpu','This computer']];
const side=stage.querySelector('.side'),item=(p,t)=>{const i=el('i'),q=pic('info');q.classList.add('hq');i.dataset.n=t;i.append(p,el('span',t),q);return i};
side.append(el('b','Evolve AI'),...SIDE.map(([p,t])=>item(pic(p),t)),box('foot',item(el('u'),'Node active'),item(pic('brain'),'Brain Selection'),item(el('u','M','me'),'Marie')));
const mark=n=>side.querySelectorAll('i').forEach(x=>x.classList.toggle('on',x.dataset.n===n)),find=n=>side.querySelector(`[data-n="${n}"]`);
const hand=el('div',null,'hand');stage.append(hand);
const live=my=>({
  say(t){if(my===token)$('cap').textContent=t},
  view(nav,...k){if(my!==token)return;stage.classList.toggle('bare',!nav);mark(nav);stage.querySelectorAll('.tellbox').forEach(x=>x.remove());scene.replaceChildren(...k);hand.classList.remove('on')},
  point(e){if(my!==token||STILL)return;const a=e.getBoundingClientRect();if(!a.width)return;const b=stage.getBoundingClientRect();hand.style.transform=`translate(${a.left-b.left+Math.min(a.width*.6,a.width-6)}px,${a.top-b.top+a.height*.6}px)`;hand.classList.add('on')},
  mark(n){if(my===token)mark(n)},info:n=>find(n).querySelector('.hq'),user:()=>find('Marie'),
  tell(n,t){const b=box('tellbox in',el('b',n),el('p',t));if(my===token){const a=find(n).getBoundingClientRect(),s=stage.getBoundingClientRect();if(a.width){b.style.top=a.bottom-s.top+6+'px';b.style.left='12px'}stage.append(b)}return b},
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
  try{await play(i,kit(live(my)))}catch(e){if(e!=='stop')throw e;return}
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
 live(token).view('Intra Source',t,box('askbox',el('span'),el('i')),box('modes',...['Chat','Code','Documents'].map(x=>el('span',x)),el('span','Intra Source','on'),el('em',BRAIN)))}
Promise.all(CHAPTERS.map((_,i)=>measure(i))).then(()=>{$('len').textContent=fmt(LEN.reduce((a,b)=>a+b,0))+' minutes';paint()});
window.TOUR={open,LEN,CHAPTERS};requestAnimationFrame(t=>{last=t;tick(t)});
})();
