// A server-backed clock-in gate. It never discards the current sale or forms.
(()=>{
 const app=location.pathname.startsWith('/office')?'office':location.pathname.startsWith('/pos')?'pos':'ops';
 let dialog=null,state=null,busy=false,checking=false,needsBoot=false;
 function close(){dialog?.close();}
 function show(access){
  state=access;
  if(!dialog){
   dialog=document.createElement('dialog');dialog.id='workAccessDialog';dialog.className='workAccessDialog';
   dialog.setAttribute('aria-labelledby','workAccessTitle');dialog.addEventListener('cancel',event=>event.preventDefault());
   dialog.innerHTML='<h2 id="workAccessTitle">Clock in to continue</h2><p data-work-access-person></p><p>You must be clocked in to use this application.</p><p data-work-access-status role="status"></p><div class="workAccessActions"><button type="button" class="primary" data-work-access-in>Clock In</button><button type="button" data-work-access-check>Check Again</button><button type="button" data-work-access-out>Sign Out</button></div>';
   document.body.append(dialog);
   dialog.querySelector('[data-work-access-in]').onclick=punch;
   dialog.querySelector('[data-work-access-check]').onclick=()=>check();
   dialog.querySelector('[data-work-access-out]').onclick=()=>{
    if(busy)return;
    if(app==='pos'&&unfinished()){
     dialog.querySelector('[data-work-access-status]').textContent='You have unfinished entries. Clock in to finish or save your work before signing out.';return;
    }
    // Existing sign-out handlers retain their unfinished-work confirmations.
    (document.getElementById(app==='pos'?'signOut':'opsBottomSignOut')||document.getElementById('logout'))?.click();
   };
  }
  dialog.querySelector('[data-work-access-person]').textContent=access.name+' · '+(app==='pos'?'DESK':'STORE OPS');
  dialog.querySelector('[data-work-access-status]').textContent=access.require_location?'Your assigned work-site location will be checked when you clock in.':'';
  if(!dialog.open){dialog.showModal();dialog.querySelector('[data-work-access-in]').focus();}
 }
 function enter(access,startup=false){
  if(app==='office'||!access){close();return true;}
  state=access;
  if(access.allowed){
   close();
   if(startup&&access.changes?.length)window.reviewCardChanges(access.changes,false,false);
   return true;
  }
  needsBoot=needsBoot||startup;show(access);return false;
 }
 async function resume(access){
  if(!enter(access))return;
  if(needsBoot){needsBoot=false;await boot();}
 }
 async function check(){
  if(checking||busy||typeof user==='undefined'||!user||app==='office')return;
  checking=true;
  try{await resume(await api('account/work-access'));}
  catch(error){if(dialog?.open)dialog.querySelector('[data-work-access-status]').textContent=error.message;}
  finally{checking=false;}
 }
 function position(){
  if(!window.isSecureContext||!navigator.geolocation)throw Error('Use the secure Operations address and allow location access to clock in.');
  return new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(p=>resolve({latitude:p.coords.latitude,longitude:p.coords.longitude,accuracy:p.coords.accuracy}),()=>reject(Error('Allow location access at your assigned work site, then try again.')),{enableHighAccuracy:true,maximumAge:0,timeout:15000}));
 }
 async function punch(){
  if(busy||!user)return;busy=true;
  const person=user;for(const button of dialog.querySelectorAll('button'))button.disabled=true;
  const status=dialog.querySelector('[data-work-access-status]');status.textContent='Checking your clock status…';
  try{
   state=await api('account/work-access');
   if(!state.allowed){
    const data={action:'in'};
    if(state.require_location){status.textContent='Checking your location…';data.position=await position();}
    if(user!==person)return;
    const recorded=await api('workforce/punch',data);
    if(recorded.changes?.length&&user===person)await window.reviewCardChanges(recorded.changes);
   }
   await resume(await api('account/work-access'));
  }catch(error){
   status.textContent=error.message;
   // Another device may have clocked the same employee in while we checked.
   if(error.status===409)try{await resume(await api('account/work-access'));}catch{}
  }finally{busy=false;for(const button of dialog.querySelectorAll('button'))button.disabled=false;}
 }
 window.WorkAccess={enter,check,signOut:()=>{needsBoot=false;state=null;close();}};
 setInterval(()=>{if(!document.hidden)check();},10000);
 window.addEventListener('focus',()=>check());
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)check();});
})();

// Show the full change after the punch has been recorded, including on shared PIN clocks.
window.reviewCardChanges=async function(changes,quick=false,clocked=true){
 if(!changes?.length||document.querySelector('dialog.employeeReview[open]'))return;
 const person=user;
 for(const [index,item] of changes.entries()){
  if(person!==user)return;
  const decision=await new Promise(resolve=>{
   const d=document.createElement('dialog');
   d.className='workAccessDialog employeeReview';
   d.setAttribute('aria-labelledby','employeeReviewTitle');
   const kind=!item.before?'added':!item.after?'removed':'edited';
   d.innerHTML=`<strong>${clocked?'Clock-in recorded · ':''}Change ${index+1} of ${changes.length}</strong>
   <h2 id="employeeReviewTitle">Time card ${kind}</h2>
   <p data-summary></p><p data-reason></p><div data-times></div>
   <p>Do you agree with this change? Reject it if you have questions. Your response goes to accounting and leaves the recorded times unchanged.</p>
   <label>Note for accounting (optional)<textarea rows="2" maxlength="500"></textarea></label>
   <p role="alert"></p><div class="workAccessActions"><button type="button" data-answer="accepted" class="primary">Accept</button><button type="button" data-answer="rejected">Reject</button></div>`;
   d.querySelector('[data-summary]').textContent=item.employee+' · '+item.actor+' · '+item.at.slice(0,16).replace('T',' ');
   d.querySelector('[data-reason]').textContent='Reason: '+item.reason;
   const stamp=value=>{
    if(!value)return 'Open';
    const [day,clock]=value.split('T'),[h,m,sec]=clock.split(':');
    return day.slice(5).replace('-','/')+'/'+day.slice(0,4)+' · '+(Number(h)%12||12)+':'+m+(sec&&sec!=='00'?':'+sec:'')+(Number(h)<12?' AM':' PM');
   };
   for(const [label,card] of [['Before',item.before],['After',item.after]]){
    const part=document.createElement('section'),title=document.createElement('strong');
    title.textContent=label;part.append(title);
    const lines=card?['In: '+stamp(card.start),'Out: '+stamp(card.end),...card.breaks.flatMap(b=>['Break: '+stamp(b.start),'Return: '+stamp(b.end)])]:['No time card'];
    for(const line of lines){const div=document.createElement('div');div.textContent=line;part.append(div);}
    d.querySelector('[data-times]').append(part);
   }
   let busy=false;
   const timer=setInterval(()=>{if(person!==user||!d.open)d.close();},500);
   const expiry=quick?setTimeout(()=>d.close(),175000):null;
   d.onclose=()=>{clearInterval(timer);clearTimeout(expiry);d.remove();resolve(d.returnValue==='saved');};
   d.setAttribute('closedby','none');
   d.oncancel=e=>e.preventDefault();
   d.onclick=async e=>{
    const b=e.target.closest('[data-answer]');if(!b||busy)return;
    if(!b.dataset.answer||user!==person){d.close();return;}
    busy=true;for(const btn of d.querySelectorAll('button'))btn.disabled=true;
    try{
     await api('workforce/'+(quick?'quick/':'')+'answer-card-change',{audit:item.id,response:b.dataset.answer,note:d.querySelector('textarea').value});
     d.close('saved');
    }catch(err){
     if(err.status===409){d.close('saved');return;}
     d.querySelector('[role=alert]').textContent=err.message;
     busy=false;for(const btn of d.querySelectorAll('button'))btn.disabled=false;
    }
   };
   document.body.append(d);d.showModal();const heading=d.querySelector('h2');heading.tabIndex=-1;heading.focus();
  });
  if(!decision)return;
 }
};
