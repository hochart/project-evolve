'use strict';
const $=id=>document.getElementById(id);
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e}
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
const MODELS=[["Qwen 2.5 Coder 1.5B", 1.0, "Code, for small devices"], ["Qwen 2.5 Coder 7B", 4.7, "Code, the Evolve default"], ["Qwen 2.5 Coder 14B", 9.0, "Stronger code model"], ["Qwen 3.5 2B", 3.1, "General use"], ["Qwen 3.5 9B", 7.6, "General use"], ["Qwen 3.5 27B", 20.0, "General use, large"], ["DeepSeek R1 1.5B", 1.1, "Reasoning, for small devices"], ["DeepSeek R1 8B", 5.2, "Reasoning"], ["DeepSeek R1 14B", 9.0, "Reasoning"], ["DeepSeek R1 32B", 20.0, "Reasoning, large"], ["DeepSeek R1 70B", 43.0, "Reasoning, very large"], ["Gemma 4 E2B", 7.5, "General use"], ["Gemma 4 12B", 8.0, "General use"], ["Gemma 4 31B", 20.0, "General use, large"], ["Phi-4 Mini", 2.5, "General use, for small devices"], ["Ministral 3 3B", 3.0, "General use"], ["Ministral 3 8B", 6.0, "General use"], ["gpt-oss 20B", 14.0, "Reasoning and tools"], ["gpt-oss 120B", 65.0, "Reasoning, very large"]];
function fit(gb){
  document.querySelectorAll('#mem button').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.gb===gb)));
  const ok=MODELS.filter(m=>m[1]*1.1+1<=gb*.75).sort((a,b)=>b[1]-a[1]).slice(0,6);
  $('list').replaceChildren(...ok.map(([n,s,a])=>{const d=el('div');d.append(el('b',n),el('em',s+' GB'),el('span',a));return d}));
}
[8,16,24,32,64].forEach(g=>{const b=el('button',g+' GB');b.type='button';b.dataset.gb=g;b.onclick=()=>fit(g);$('mem').append(b)});
fit(16);
