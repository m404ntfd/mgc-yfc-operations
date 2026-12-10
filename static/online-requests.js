/* Shared availability is server-owned; browser timers never decide acceptance. */
function onlineRequestsMarkup(){
 const value=state.onlineRequests;
 const status=value?`Online Requests are ${value.paused?'paused':'active'}`:'Checking Online Requests…';
 const until=value?.paused?`<span>Automatically resumes ${esc(onlineRequestsDate(value.paused_until))}.</span>`:'';
 const blocked=value?.blocked_dates?.length||0;
 return `<div class="onlineRequestsControl"><div role="status"><strong><span aria-hidden="true">${value?.paused?'⏸':'●'}</span> ${status}</strong>${until}${blocked?`<span>${blocked} upcoming pickup date${blocked===1?' is':'s are'} blocked.</span>`:''}</div>${can('review_requests')&&value?`<button type="button" data-online-pause>Pause Online Requests</button><button type="button" data-online-blockouts>Block out dates</button>${value.paused?'<button type="button" class="secondary" data-online-resume>Resume now</button>':''}`:''}</div>`;
}
function onlineRequestsDate(stamp){return new Date(stamp*1000).toLocaleString('en-US',{timeZone:'America/Chicago',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'});}
const onlineRequestsDialog=document.createElement('dialog');
onlineRequestsDialog.id='onlineRequestsDialog';
onlineRequestsDialog.setAttribute('aria-labelledby','onlineRequestsTitle');
onlineRequestsDialog.innerHTML=`<h2 id="onlineRequestsTitle">Pause Online Requests</h2><p>Pause new online donation pickup requests on coastyfc.com, thriftmart.coastyfc.com, and binopoly.coastyfc.com.</p><p>Existing requests and appointments stay available. Requests reopen automatically when the pause ends.</p><div class="onlinePauseChoices"><button type="button" data-pause-hours="8">8 hours</button><button type="button" data-pause-hours="12">12 hours</button><button type="button" data-pause-hours="24">24 hours</button></div><p id="onlinePauseError" role="alert"></p><button type="button" class="secondary" data-pause-close>Cancel</button>`;
document.body.append(onlineRequestsDialog);
let onlinePauseBusy=false,onlinePauseRevision=0;
$('pendingOverview').addEventListener('click',async event=>{
 const pause=event.target.closest('[data-online-pause]'),resume=event.target.closest('[data-online-resume]');
 if(!pause&&!resume)return;
 if(onlinePauseBusy)return;
 if(resume){await onlineRequestsSave({resume:true,revision:state.onlineRequests.revision},resume);return;}
 onlinePauseRevision=state.onlineRequests.revision;
 $('onlinePauseError').textContent='';onlineRequestsDialog.showModal();
});
async function onlineRequestsSave(data,button){
 onlinePauseBusy=true;button.disabled=true;
 for(const b of onlineRequestsDialog.querySelectorAll('button'))b.disabled=true;
 try{
  state.onlineRequests=await api('online-requests',data);renderTotals();
  onlineRequestsDialog.close();toast(data.resume?'Online Requests are active.':`Online Requests are paused until ${onlineRequestsDate(state.onlineRequests.paused_until)}.`);
 }catch(error){if(onlineRequestsDialog.open)$('onlinePauseError').textContent=error.message;else toast(error.message);await refresh();}
 finally{onlinePauseBusy=false;button.disabled=false;for(const b of onlineRequestsDialog.querySelectorAll('button'))b.disabled=false;}
}
onlineRequestsDialog.addEventListener('cancel',event=>{if(onlinePauseBusy)event.preventDefault();});
onlineRequestsDialog.addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button||onlinePauseBusy)return;
 if(button.hasAttribute('data-pause-close')){onlineRequestsDialog.close();return;}
 if(button.dataset.pauseHours)onlineRequestsSave({hours:Number(button.dataset.pauseHours),revision:onlinePauseRevision},button);
});

const onlineBlockoutDialog=document.createElement('dialog');
onlineBlockoutDialog.id='onlineBlockoutDialog';onlineBlockoutDialog.setAttribute('aria-labelledby','onlineBlockoutTitle');
onlineBlockoutDialog.innerHTML=`<div class="onlineBlockoutHeader"><h2 id="onlineBlockoutTitle">Block out pickup dates</h2><button type="button" class="secondary" data-blockout-close aria-label="Close blocked dates">×</button></div><p>Choose dates that customers cannot select on the online donation pickup calendar. Existing requests and appointments stay unchanged.</p><div class="onlineBlockoutFields"><label><span>Start date</span><input type="date" id="onlineBlockoutStart" required></label><label><span>End date <small>(optional)</small></span><input type="date" id="onlineBlockoutEnd"></label></div><p class="onlineBlockoutHelp">Leave the end date blank to block one day. Both dates are included in a range.</p><button type="button" data-blockout-add>Block these dates</button><p id="onlineBlockoutStatus" role="status"></p><p id="onlineBlockoutError" role="alert"></p><h3>Upcoming blocked dates</h3><div id="onlineBlockoutList"></div><div class="onlineBlockoutFooter"><button type="button" class="secondary" data-blockout-close>Done</button></div>`;
document.body.append(onlineBlockoutDialog);
let onlineBlockoutBusy=false,onlineBlockoutRevision=0;
function onlineBlockoutLabel(day){return new Date(day+'T12:00:00').toLocaleDateString('en-US',{weekday:'short',month:'long',day:'numeric',year:'numeric'});}
function onlineBlockoutRender(){
 const value=state.onlineRequests;onlineBlockoutRevision=value.revision;
 const today=new Date(value.server_now*1000).toLocaleDateString('en-CA',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'});
 $('onlineBlockoutStart').min=today;$('onlineBlockoutEnd').min=today;
 const dates=value.blocked_dates||[];
 $('onlineBlockoutList').innerHTML=dates.length?dates.map(day=>`<div class="onlineBlockoutRow"><span>${esc(onlineBlockoutLabel(day))}</span><button type="button" class="secondary" data-blockout-remove="${esc(day)}" aria-label="Remove ${esc(onlineBlockoutLabel(day))}">Remove</button></div>`).join(''):'<p>No upcoming dates are blocked.</p>';
}
function onlineBlockoutLock(busy){onlineBlockoutBusy=busy;onlineBlockoutDialog.setAttribute('aria-busy',String(busy));for(const field of onlineBlockoutDialog.querySelectorAll('button,input'))field.disabled=busy;}
$('pendingOverview').addEventListener('click',async event=>{
 if(!event.target.closest('[data-online-blockouts]')||onlineBlockoutBusy||!can('review_requests'))return;
 $('onlineBlockoutStart').value='';$('onlineBlockoutEnd').value='';$('onlineBlockoutError').textContent='';$('onlineBlockoutStatus').textContent='Checking available dates…';$('onlineBlockoutList').replaceChildren();
 onlineBlockoutDialog.showModal();onlineBlockoutLock(true);
 try{state.onlineRequests=await api('online-requests');onlineBlockoutRender();$('onlineBlockoutStatus').textContent='';}
 catch(error){$('onlineBlockoutError').textContent=error.message;$('onlineBlockoutStatus').textContent='';}
 finally{onlineBlockoutLock(false);$('onlineBlockoutStart').focus();}
});
onlineBlockoutDialog.addEventListener('cancel',event=>{if(onlineBlockoutBusy)event.preventDefault();});
onlineBlockoutDialog.addEventListener('click',async event=>{
 const button=event.target.closest('button');if(!button||onlineBlockoutBusy)return;
 if(button.hasAttribute('data-blockout-close')){onlineBlockoutDialog.close();return;}
 let data;
 if(button.hasAttribute('data-blockout-add')){
  if(!$('onlineBlockoutStart').reportValidity()||!$('onlineBlockoutEnd').reportValidity())return;
  data={action:'add',start:$('onlineBlockoutStart').value,end:$('onlineBlockoutEnd').value};
 }else if(button.dataset.blockoutRemove)data={action:'remove',date:button.dataset.blockoutRemove};else return;
 onlineBlockoutLock(true);$('onlineBlockoutError').textContent='';$('onlineBlockoutStatus').textContent='Saving…';
 try{
  state.onlineRequests=await api('online-requests/blockouts',{...data,revision:onlineBlockoutRevision});onlineBlockoutRender();renderTotals();
  $('onlineBlockoutStatus').textContent=data.action==='add'?'Pickup dates blocked.':'Pickup date reopened.';
  if(data.action==='add'){$('onlineBlockoutStart').value='';$('onlineBlockoutEnd').value='';}
 }catch(error){
  $('onlineBlockoutError').textContent=error.message;$('onlineBlockoutStatus').textContent='';
  try{state.onlineRequests=await api('online-requests');onlineBlockoutRender();renderTotals();}catch{}
 }finally{onlineBlockoutLock(false);}
});
