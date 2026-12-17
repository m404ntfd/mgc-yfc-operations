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
    const recorded=await window.clockPunchApproval(payload=>api('workforce/punch',payload),data,()=>user===person&&dialog.open,position);
    if(!recorded)return;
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

// Shared by the PIN clock, staff time clock, and DESK / STORE OPS entry gate.
window.clockPunchApproval=async function(send,data,current,locate){
 let info;
 try{return await send(data)}
 catch(err){info=err.details?.approval;if(!info)throw err}
 if(!current())return null;
 const box=document.createElement('dialog');
 box.className='workAccessDialog';
 box.setAttribute('aria-labelledby','approvalHeading');
 box.innerHTML='<form><h2 id="approvalHeading">Manager approval required</h2><p data-why></p><p data-help></p><label hidden>Four-digit approval code<input name="code" type="text" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="off"></label><p role="alert"></p><div class="workAccessActions"><button type="submit" class="primary">Request code</button><button type="button">Cancel</button></div></form>';
 const form=box.querySelector('form'),input=form.elements.code,buttons=form.querySelectorAll('button');
 const alert=box.querySelector('[role=alert]');
 let busy=false,expires=0,recorded=null,deliveryTimer;
 async function delivery(check){
  if(!current()||!box.open||!info.active||info!==check)return;
  try{
   const {approval_status:status}=await send({action:'in',approval_action:'status'});
   if(!box.open||info!==check||!current())return;
   if(status==='accepted'){
    box.querySelector('[data-help]').textContent='Text accepted by the messaging service. Ask your manager for the code.';
    return;
   }
   if(!busy&&['failed','expired'].includes(status)){
    show({...info,active:false},status==='failed'?'Text service did not confirm acceptance. Contact a manager or retry after one minute.':'Code expired. Request a new code.');
    return;
   }
  }catch(err){if(err.status===401){box.close();return}}
  if(box.open&&info===check)deliveryTimer=setTimeout(()=>delivery(check),3000);
 }
 function show(next,message=''){
  info=next;alert.textContent=message;
  clearTimeout(deliveryTimer);
  if(info.active)deliveryTimer=setTimeout(()=>delivery(info),2000);
  expires=Date.now()+info.remaining*1000;
  box.querySelector('[data-why]').textContent=info.reason+'. The manager code is valid for '+info.minutes+' minute'+(info.minutes===1?'':'s')+'.';
  box.querySelector('[data-help]').textContent=info.active?'Code requested. Ask a manager for the code and enter it below.':'Request a text to your designated managers before clocking in.';
  input.value='';input.required=info.active;input.parentElement.hidden=!info.active;
  buttons[0].textContent=info.active?'Verify & clock in':'Request code';
  (info.active?input:buttons[0]).focus();
 }
 buttons[1].onclick=()=>box.close();
 box.oncancel=e=>{if(busy)e.preventDefault()};
 form.onsubmit=async e=>{
  e.preventDefault();
  if(busy||!current())return;
  busy=true;buttons.forEach(b=>b.disabled=true);
  alert.textContent=info.active?'Verifying…':'Requesting code…';
  try{
   const payload={...data,approval_action:info.active?'verify':'request'};
   if(info.active)payload.approval_code=input.value;
   if(data.position)payload.position=await locate();
   if(!current()||!box.open)return;
   const result=await send(payload);
   if(result.approval)show(result.approval);
   else if(result.no_approval_needed){box.close();throw Error('Approval is no longer needed. Select Clock in again.')}
   else{recorded=result;box.close()}
  }catch(err){
   if(err.details?.approval)show(err.details.approval,err.message);
   else if(!box.open){recorded={error:err};}
   else alert.textContent=err.message;
  }finally{busy=false;buttons.forEach(b=>b.disabled=false)}
 };
 document.body.append(box);
 const closed=new Promise(resolve=>box.addEventListener('close',resolve,{once:true}));
 box.showModal();show(info);
 const timer=setInterval(()=>{
  if(!current()&&!busy)box.close();
  else if(info.active&&!busy&&Date.now()>=expires)show({...info,active:false},'Code expired. Request a new code.');
 },500);
 await closed;clearInterval(timer);clearTimeout(deliveryTimer);box.remove();
 if(recorded?.error)throw recorded.error;
 return recorded;
};

// Browser tabs can stay open across a server upgrade. Compare the version seen
// at initial boot with the version returned for the new authenticated session.
(()=>{
 let loaded=null,offered=null;
 window.checkWebLoginVersion=(session,clean)=>{
  if(!session.version)return;
  loaded??=session.version;
  if(!session.user){offered=null;return}
  if(loaded===session.version||offered===session.version||window.pywebview?.api)return;
  offered=session.version;
  const name=session.user.name;
  function offer(){
   if(!user||user.name!==name||offered!==session.version||window.pywebview?.api)return;
   if(document.hidden||document.querySelector('dialog[open]')||!clean()){setTimeout(offer,2000);return}
   if(confirm('An updated version of this app is available from Operations. Reload now?')&&clean())location.reload();
  }
  setTimeout(offer,1200);
 };
})();
// BEGIN DEVICE LOGIN UPDATE
// A new login resets the check even when the same cashier returns on the same computer.
(()=>{
 let session=null;
 window.resetLoginUpdate=()=>{session?.close?.();session=null};
 window.checkLoginUpdate=(kind,name,valid,clean)=>{
  if(session?.name===name&&session.kind===kind)return;
  window.resetLoginUpdate();
  const state=session={kind,name};
  const title={desk:'DESK',office:'OFFICE',orders:'Print Shop Order Manager'}[kind];
  const current=()=>session===state&&valid();
  const hooks=kind==='office'?'officeUpdate':'opsUpdate';
  let modal=null,installing=false,frozen=false,timer=null;
  const prior={};
  function hook(key,fn){if(!(key in prior))prior[key]=window[key];window[key]=fn}
  function close(){
   clearTimeout(timer);window.removeEventListener('pywebviewready',check);
   modal?.close();modal?.remove();
   for(const [key,value] of Object.entries(prior))window[key]=value;
  }
  state.close=close;
  const safe=()=>current()&&clean()&&![...document.querySelectorAll('dialog[open]')].some(d=>d!==modal);
  async function check(){
   if(!current())return;
   const native=window.pywebview?.api;
   const checkVersion=native?.[kind+'_check_update'],restart=native?.[kind+'_restart_update'];
   if(!checkVersion||!restart)return;
   window.removeEventListener('pywebviewready',check);
   if(state.checked)return;
   state.checked=true;
   if(kind!=='office')hook('opsUpdateSessionReady',current);
   let offer;
   try{
    offer=await checkVersion();
    if(!current())return;
    if(offer?.error)throw Error(offer.error);
   }catch(err){
    if(current()){
     state.checked=false;
     timer=setTimeout(check,300000);
    }
    return;
   }
   if(!offer?.available&&!offer?.blocked)return;
   function prompt(){
    if(!current())return;
    if(!safe()||document.hidden){timer=setTimeout(prompt,1500);return}
    modal=document.createElement('dialog');modal.className='workAccessDialog';modal.id='deviceLoginUpdate';
    modal.innerHTML='<h2>Application update</h2><p role="status"></p><div class="workAccessActions"><button type="button" class="primary">Update and restart</button><button type="button">Later</button></div>';
    const status=modal.querySelector('p'),[update,later]=modal.querySelectorAll('button');
    if(offer.blocked){
     status.textContent='Ask an administrator to update the Operations server to '+offer.minimum_server+' before updating '+title+'.';
     update.hidden=true;later.textContent='Close';
    }else status.textContent=title+' '+offer.version+' is available. Update this device and restart the application?';
    later.onclick=close;
    modal.oncancel=e=>{e.preventDefault();if(!installing)close()};
    document.body.append(modal);modal.showModal();
    update.onclick=async()=>{
     if(installing)return;
     if(!safe()){status.textContent='Finish or save your work before updating.';return}
     installing=true;update.disabled=later.disabled=true;
     status.textContent='Preparing the update…';
     function unfreeze(){
      if(!frozen)return;
      frozen=false;window.posUpdateInstalling=false;document.body.inert=false;modal.inert=false;
     }
     hook(hooks+'Freeze',()=>{
      if(!installing||window.posUpdateInstalling||!modal.open||!safe())return false;
      frozen=true;window.posUpdateInstalling=true;document.body.inert=true;modal.inert=true;
      status.textContent='Downloading and verifying '+title+'…';return true;
     });
     hook(hooks+'CanRestart',()=>frozen&&modal.open&&safe());
     hook(hooks+'Unfreeze',unfreeze);
     try{
      const result=await restart(offer.version);
      if(!result?.ok)throw Error(result?.error||'Try again later.');
     }catch(err){
      unfreeze();installing=false;update.disabled=later.disabled=false;
      status.textContent=title+' stayed open. '+err.message;
     }
    };
   }
   prompt();
  }
  window.addEventListener('pywebviewready',check,{once:true});
  check();
 };
})();
// END DEVICE LOGIN UPDATE
