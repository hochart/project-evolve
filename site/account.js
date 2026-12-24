'use strict';
const $=id=>document.getElementById(id);
const views=['load','off','in','sent','home'];
const view=v=>views.forEach(x=>$(x).hidden=x!==v);
const say=(id,t,bad)=>{$(id).textContent=t||'';$(id).className='msg'+(bad?' bad':'')};
const REPO='https://raw.githubusercontent.com/hochart/project-evolve/main/install.sh';
const cfg=window.EVOLVE||{};
function problem(e){
  const c=e&&(e.code||e.error_code)||'',m=e&&e.message||'';
  if(/rate_limit/.test(c)||e?.status===429)return'Too many emails were requested. Wait a few minutes, then try again.';
  if(c==='email_address_not_authorized'||/not authorized/i.test(m))return"This site can't email that address yet. Please try again another day.";
  if(c==='email_address_invalid'||c==='validation_failed')return'That email address was not accepted. Check it and try again.';
  if(c==='otp_expired')return'That code is wrong or has expired. Request a new email.';
  if(e?.name==='AuthRetryableFetchError'||/fetch/i.test(m))return"The sign-in service can't be reached. Check your internet and try again.";
  return'That did not work. Please try again.';
}
const STEPS={
  mac:[['Open Terminal','Press Command and Space together, type Terminal, then press Enter.'],['Paste this line and press Enter','',1],['Open Evolve AI','It opens by itself when the install ends. Next time, use its icon. It then helps you choose a model and turn on your node.']],
  linux:[['Open a terminal',''],['Paste this line and press Enter','You need Git and Python 3.10 or newer.',1],['Open Evolve AI','It is in your app menu. It then helps you choose a model and turn on your node.']],
};
const NOTES={mac:'If the installer says Git or Python is missing, it tells you how to get it. Run the same line again afterwards.',win:"Windows isn't ready yet. Your account is saved, so you can come back and install it later.",phone:"A phone can't run Evolve by itself. Open this page on a computer and install it there."};
function os(k){
  document.querySelectorAll('[data-os]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.os===k)));
  $('do').replaceChildren(...(STEPS[k]||[]).map(([t,p,cmd])=>{
    const li=document.createElement('li'),d=document.createElement('div'),h=document.createElement('h3');h.textContent=t;d.append(h);
    if(p){const x=document.createElement('p');x.textContent=p;d.append(x)}
    if(cmd){const c=document.createElement('div'),code=document.createElement('code'),b=document.createElement('button');c.className='cmd';code.textContent='curl -fsSL '+REPO+' | bash';b.className='btn sm';b.type='button';b.textContent='Copy';
      b.onclick=()=>navigator.clipboard.writeText(code.textContent).then(()=>{b.textContent='Copied'},()=>{getSelection().selectAllChildren(code);b.textContent='Selected'});c.append(code,b);d.append(c)}
    li.append(d);return li}));
  $('note').hidden=!NOTES[k];$('note').textContent=NOTES[k]||'';
}
document.querySelectorAll('[data-os]').forEach(b=>b.onclick=()=>os(b.dataset.os));
const ua=navigator.userAgent;
os(/Android|iPhone|iPad|Mobile/i.test(ua)?'phone':/Windows/i.test(ua)?'win':/Linux/i.test(ua)?'linux':'mac');

if(!cfg.url||!cfg.key)view('off');
else{
  const failed=new URLSearchParams(location.hash.slice(1)).get('error_code');
  const sb=supabase.createClient(cfg.url,cfg.key);
  const show=s=>{if(s){$('me').textContent=s.user.email;view('home')}else if($('sent').hidden)view('in')};
  sb.auth.onAuthStateChange((e,s)=>show(s));
  if(failed){say('m1',problem({code:failed}).replace('code','link'),true);history.replaceState(null,'',location.pathname)}
  $('mail').onsubmit=async e=>{
    e.preventDefault();const b=e.submitter||$('mail').querySelector('button'),email=$('email').value.trim();b.disabled=true;say('m1','Sending');
    const{error}=await sb.auth.signInWithOtp({email,options:{emailRedirectTo:location.origin+'/account'}});b.disabled=false;
    if(error)return say('m1',problem(error),true);
    say('m1');say('m2');$('to').textContent=email;$('code').value='';view('sent');$('code').focus();
  };
  $('codeF').onsubmit=async e=>{
    e.preventDefault();const b=$('codeF').querySelector('button');b.disabled=true;say('m2','Checking');
    const{error}=await sb.auth.verifyOtp({email:$('to').textContent,token:$('code').value.replace(/\s/g,''),type:'email'});b.disabled=false;
    say('m2',error?problem(error):'',!!error);
  };
  $('again').onclick=()=>{view('in');$('email').focus()};
  $('out').onclick=async()=>{await sb.auth.signOut({scope:'local'});view('in')};
  let sure=0;$('del').onclick=async()=>{
    if(Date.now()-sure>15000){sure=Date.now();$('del').textContent='Yes, delete my account';return say('m3','This removes your email from Evolve and cannot be undone. Anything on your computer stays there.',true)}
    $('del').disabled=true;const{error}=await sb.rpc('delete_my_account');$('del').disabled=false;$('del').textContent='Delete account';sure=0;
    if(error)return say('m3','The account could not be deleted. Please try again.',true);
    await sb.auth.signOut({scope:'local'});say('m3');say('m1','Your account is deleted.');view('in');
  };
}
