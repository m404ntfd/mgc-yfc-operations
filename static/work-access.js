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
  if(access.allowed){close();return true;}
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
    await api('workforce/punch',data);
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
