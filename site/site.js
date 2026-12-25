'use strict';
const $=id=>document.getElementById(id);
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e}
addEventListener('scroll',()=>$('nav').classList.toggle('on',scrollY>8),{passive:true});
/* what leaves the computer */
const THINGS=['Chats','Documents','Approved sources','What Evolve knows about you','Team answers','Proven lessons'];
const WAYS=[
  ['With an installed model','Nowhere',[],'Nothing is sent to an AI company. Your question is answered on this computer.'],
  ['With a cloud model','The AI company you chose',[0,5],'The chat you send, and any lesson that fits it. Documents go only after you agree, and what Evolve knows about you only if you turn that on. Approved sources and team answers are never sent.'],
  ['With a team','Your colleagues’ computers',[4,5],'Approved answers and proven lessons, encrypted. Chats, documents and approved sources are never shared.'],
];
THINGS.forEach(t=>$('things').append(el('li',t)));
function way(i){
  document.querySelectorAll('#ways button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k===i)));
  const[,where,go,what]=WAYS[i];[...$('things').children].forEach((li,k)=>li.classList.toggle('goes',go.includes(k)));
  $('where').textContent=where;$('what').textContent=what;$('flow').classList.toggle('shut',!go.length);
}
WAYS.forEach(([t],i)=>{const b=el('button',t);b.type='button';b.onclick=()=>way(i);$('ways').append(b)});way(0);
/* what each menu item does, in the same words as the app */
const PARTS=[["Documents", "Ask questions about your own files. Evolve reads the folders you choose and shows which file each answer came from.", ["Add a folder.", "Wait until Evolve has read it.", "Choose Documents under the message box and ask."]], ["Intra Source", "Your library of trusted sources. Answers come only from sources a person has approved, with the exact words shown.", ["Add a file, a web page or some text.", "Open it, check it and approve it.", "Choose Intra Source under the message box and ask."]], ["About you", "What Evolve remembers about you, so you don't have to repeat yourself.", ["Write something useful, such as your job or the language you prefer.", "Change or delete it at any time.", "It stays on this computer unless you allow it for cloud models."]], ["Lessons", "Fixes that Evolve has learned while writing code. It uses the tested ones when a similar task comes up.", ["Open a lesson to see the mistake, the fix and its test.", "Lessons marked \"Test passed\" are used by themselves.", "To create a new one, use Evolve loop."]], ["Evolve loop", "Lets the AI try a coding task, test its own work and correct itself. It's mostly for people who write code.", ["Describe the task.", "Add a test that shows when it is right.", "Turn on learning to keep the fix as a lesson."]], ["Websites", "Build a website by describing it. You don't need to write code.", ["Click New website and say what your business does.", "Ask for changes in plain words, such as \"add a menu page\".", "Download the finished site as a ZIP file."]], ["Team", "Connect the computers in your office, so everyone gets the same approved answers.", ["Create a team and give the code to a colleague.", "Check that both screens show the same number, then approve.", "Add answers. Your colleagues can suggest more."]], ["This computer", "Shows how your computer is doing and which AI models are installed.", ["Look at CPU, Memory and Disk. Each has its own explanation.", "Install a model that fits your computer.", "Remove models you don't use to free space."]],["Brain Selection", "The brain is the AI model that answers you. Evolve suggests one for your work and lists the free ones that fit your computer.", ["Tell Evolve what you will use it for.", "Click Use this, or Install if it isn't on this computer yet.", "Change it at any time."]], ["Your profile", "Your name opens your profile, the screen lock and the settings. It all stays on this computer.", ["Click your name.", "Choose My profile, Security or Settings."]]];
PARTS.forEach(([t,what,how],i)=>{const d=el('details'),s=el('summary',t),o=el('ol');how.forEach(x=>o.append(el('li',x)));d.append(s,el('p',what),o);d.name='parts';d.open=i===1;$('parts').append(d)});
/* how a lesson is kept: d = removed line, a = added line */
const STEPS=[
  ['It gets something wrong','Evolve writes code for your task and runs a test on it. The test fails.','clean_name.py',[['','def clean_name(text):'],['',"    return text.strip().capitalize()"],['',''],['',"# expected \"O'Brien\""],['d',"# got \"O'brien\""]],'bad','Test failed'],
  ['It fixes the mistake','The error goes back to the model, which tries again until the test passes.','clean_name.py',[['','def clean_name(text):'],['d','    return text.strip().capitalize()'],['a',"    parts = text.strip().split(\"'\")"],['a',"    return \"'\".join(p.capitalize() for p in parts)"]],'ok','Test passed'],
  ['It writes the lesson down','The mistake, the fix and the test are saved together on your computer.','Lesson',[['','Mistake   capitalises only the first part of a name'],['','Fix       split on the apostrophe, then capitalise each part'],['','Proof     1 test, passed on this computer']],'idle','Saved on this computer'],
  ['It brings the lesson back','When a similar task comes up, Evolve gives the lesson to the model before it starts, whichever model you use.','New task',[['','Format customer names for the invoice'],['',''],['a','Lesson found: names with an apostrophe'],['a','Given to the model before it writes any code']],'idle','Lesson used'],
];
function show(i){
  $('steps').querySelectorAll('button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k===i)));
  const[, ,file,lines,kind,end]=STEPS[i],pre=el('pre');lines.forEach(([c,t])=>pre.append(el('div',t||' ',c)));
  $('pane').replaceChildren(el('header',file),pre,el('footer',end,kind));
}
STEPS.forEach(([t,d],i)=>{const li=el('li'),b=el('button'),box=el('div'),s=el('span');s.append(el('i',d));box.append(el('b',t),s);b.append(el('div',String(i+1),'n'),box);b.type='button';b.onclick=()=>show(i);li.append(b);$('steps').append(li)});
show(0);
/* same estimate as the app uses for a Mac: the model plus some room has to fit in three quarters of memory */
const MODELS=[["Qwen 2.5 Coder 1.5B", 1.0, "Code, for small devices"], ["Qwen 2.5 Coder 7B", 4.7, "Code"], ["Qwen 2.5 Coder 14B", 9.0, "Stronger code model"], ["Qwen 3.5 2B", 3.1, "General use"], ["Qwen 3.5 9B", 7.6, "General use"], ["Qwen 3.5 27B", 20.0, "General use, large"], ["DeepSeek R1 1.5B", 1.1, "Reasoning, for small devices"], ["DeepSeek R1 8B", 5.2, "Reasoning"], ["DeepSeek R1 14B", 9.0, "Reasoning"], ["DeepSeek R1 32B", 20.0, "Reasoning, large"], ["DeepSeek R1 70B", 43.0, "Reasoning, very large"], ["Gemma 4 E2B", 7.5, "General use"], ["Gemma 4 12B", 8.0, "General use"], ["Gemma 4 31B", 20.0, "General use, large"], ["Phi-4 Mini", 2.5, "General use, for small devices"], ["Ministral 3 3B", 3.0, "General use"], ["Ministral 3 8B", 6.0, "General use"], ["gpt-oss 20B", 14.0, "Reasoning and tools"], ["gpt-oss 120B", 65.0, "Reasoning, very large"]];
function fit(gb){
  document.querySelectorAll('#mem button').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.gb===gb)));
  const ok=MODELS.filter(m=>m[1]*1.1+1<=gb*.75).sort((a,b)=>b[1]-a[1]).slice(0,6);
  $('list').replaceChildren(...ok.map(([n,s,a])=>{const d=el('div');d.append(el('b',n),el('em',s+' GB'),el('span',a));return d}));
}
[8,16,24,32,64].forEach(g=>{const b=el('button',g+' GB');b.type='button';b.dataset.gb=g;b.onclick=()=>fit(g);$('mem').append(b)});
fit(16);
