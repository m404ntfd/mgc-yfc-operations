// Server text delivery with per-message history and explicit resend confirmation.
// Opening a phone compose window is never recorded as a successful send.
async function saveDispatchAppointment(path,payload){
 try{return await api(path,payload);}catch(error){
  if(!error.details?.cancellation_reason_required)throw error;
  const account=user?.name,info=error.details;
  const dialog=document.createElement('dialog');dialog.id='dispatchCancellationDialog';dialog.setAttribute('aria-labelledby','dispatchCancellationTitle');
  dialog.innerHTML=`<div class="dialogTop"><h2 id="dispatchCancellationTitle">Cancel appointment</h2><button type="button" data-back aria-label="Go back without canceling">✕</button></div><p>Choose why this pickup or delivery is being canceled. Selecting a reason saves the appointment.</p><p>${info.automatic_enabled?'One cancellation text will be sent automatically. Both reasons share the same once-per-appointment limit.':'Automatic cancellation texts are off in OFFICE. The reason will be saved without sending a text.'}</p><div class="dispatchCancellationChoices">${info.cancellation_options.map(option=>`<section><button type="button" data-reason="${esc(option.value)}">${esc(option.label)}</button><p>${esc(option.message)}</p></section>`).join('')}</div><button type="button" data-back>Go back</button>`;
  document.body.append(dialog);
  const reason=await new Promise(resolve=>{
   let selected=null;
   dialog.querySelectorAll('[data-back]').forEach(button=>button.onclick=()=>dialog.close());
   dialog.querySelectorAll('[data-reason]').forEach(button=>button.onclick=()=>{selected=button.dataset.reason;dialog.close();});
   dialog.addEventListener('close',()=>{dialog.remove();resolve(selected);},{once:true});
   dialog.showModal();dialog.querySelector('[data-back]').focus();
  });
  if(!reason||!account||user?.name!==account)return null;
  // The server rechecks permissions/revision and commits the cancellation and
  // its durable text together. Back, X, Escape and failed saves never send.
  return api(path,{...payload,cancellation_reason:reason});
 }
}
async function dispatchTextMessage(jobId,pickMessage=false,messageEvent=''){
 if(!user||!(can('text_contacts')||(messageEvent==='scheduled'&&(can('create_appointments')||can('review_requests')))))return;
 document.querySelector('#dispatchTextDialog')?.remove();
 const account=user.name,dialog=document.createElement('dialog');dialog.id='dispatchTextDialog';
 dialog.setAttribute('aria-labelledby','dispatchTextTitle');
 dialog.innerHTML='<h2 id="dispatchTextTitle">Text customer</h2><p role="status">Checking message history…</p><div class="dispatchTextActions"><button type="button" data-close>Close</button></div>';
 document.body.append(dialog);dialog.showModal();
 const close=()=>{dialog.close();dialog.remove();};dialog.querySelector('[data-close]').onclick=close;dialog.addEventListener('close',()=>dialog.remove());
 const alive=()=>dialog.isConnected&&user?.name===account;
 let choices=[],selected='',confirmationAvailable=false;
 function picker(){
  dialog.innerHTML=`<h2 id="dispatchTextTitle">Text customer</h2><p>Choose a message configured in OFFICE. Each text tells the customer to call the store to contact their driver. You’ll review the recipient and message before sending.</p><label for="dispatchTextChoice">Message</label><select id="dispatchTextChoice"><option value="">Choose a message…</option>${confirmationAvailable?'<option value="scheduled">Appointment confirmation</option>':''}${choices.map(p=>`<option value="preset:${esc(p.id)}">${esc(p.name)}</option>`).join('')}</select>${choices.length?'':'<p class="dispatchTextHint">No presets have been added in OFFICE yet. Ask an administrator to add a message preset.</p>'}<p role="status" data-result></p><div class="dispatchTextActions"><button class="primary" type="button" data-review>Review message</button><button type="button" data-close>Cancel</button></div>`;
  const select=dialog.querySelector('select'),review=dialog.querySelector('[data-review]');select.value=selected;
  const changed=()=>{selected=select.value;review.disabled=!selected;};
  select.onchange=changed;changed();
  dialog.querySelector('[data-close]').onclick=close;
  review.onclick=async()=>{
   review.disabled=select.disabled=true;dialog.querySelector('[data-result]').textContent='Checking message history…';
   try{const info=await api('dispatch-notifications/preview',{job_id:jobId,event:selected});if(alive())confirmation(info);}
   catch(error){if(alive()){select.disabled=false;changed();dialog.querySelector('[data-result]').textContent=error.message;}}
  };
  select.focus();
 }
 function confirmation(info){
  const last=info.latest;
  let explanation=info.pending?'This text is already waiting to be sent. A second message will not be sent.':info.confirmation_required?(last.status==='unknown'?'This message may have been sent, but sending could not be confirmed. Do you want to send it again?':'This message has already been sent to the texting service. Do you want to resend it?'):'Send this message to the customer?';
  if(!info.service_ready&&!info.pending)explanation+=' Mobiz is not connected. You can open your phone’s texting app and send it there. Operations cannot confirm whether a phone message was sent.';
  dialog.innerHTML=`<h2 id="dispatchTextTitle">${esc(info.title)}</h2><p>${esc(explanation)}</p><p><strong>${esc(info.customer)}</strong> · ${esc(info.phone)}</p>${last?`<p class="dispatchTextHistory">Last matching message: ${esc(new Date(last.created_at*1000).toLocaleString())} · ${esc(last.status==='accepted'?'Accepted by texting service':last.status)}${last.mode==='automatic'?' · Automatic':''}</p>`:''}<blockquote>${esc(info.message)}</blockquote><p role="status" data-result></p><div class="dispatchTextActions">${info.pending?'':info.service_ready?`<button class="primary" type="button" data-send>${info.confirmation_required?'Yes, resend message':'Send message'}</button>`:`<a class="button" data-compose href="${esc(smsUrl({phone:info.phone,customer:info.customer,type:'Pickup'}).split(/([?&])body=/)[0]+(/iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)?'&':'?')+'body='+encodeURIComponent(info.message))}">${info.confirmation_required?'Yes, open texting app':'Open phone texting app'}</a>`}${pickMessage?'<button type="button" data-back>Back to messages</button>':''}<button type="button" data-close>${info.pending?'Close':'No, don’t send'}</button></div>`;
  dialog.querySelector('[data-close]').onclick=close;
  const back=dialog.querySelector('[data-back]');if(back)back.onclick=picker;
  dialog.querySelector('[data-compose]')?.addEventListener('click',()=>{dialog.querySelector('[data-result]').textContent='Finish sending in your texting app. Operations has not marked this message as sent.';});
  const send=dialog.querySelector('[data-send]');
  // Keep this key AND the reviewed content through a lost response/retry.
  const requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
  const payload={job_id:jobId,revision:info.revision,event:info.event,message_version:info.message_version,request_id:requestId,resend:info.confirmation_required,confirm_id:info.confirm_id};
  if(send)send.onclick=async()=>{
   send.disabled=true;if(back)back.disabled=true;const result=dialog.querySelector('[data-result]');result.textContent='Submitting message…';
   try{const sent=await api('dispatch-notifications/send',payload);if(!alive())return;
    result.textContent=sent.message.status==='queued'?'Message queued. It will be sent by the Operations server.':sent.message.status==='accepted'?'Message accepted by the texting service.':sent.message.detail||'Message status: '+sent.message.status;dialog.querySelector('[data-close]').textContent='Close';
   }catch(error){if(alive()){result.textContent=error.message;send.disabled=false;}}
  };
  dialog.querySelector('[data-close]').focus();
 }
 try{
  const info=messageEvent?await api('dispatch-notifications/preview',{job_id:jobId,event:messageEvent}):await api('dispatch-notifications/message?job_id='+encodeURIComponent(jobId));if(!alive()){close();return;}
  choices=info.presets||[];confirmationAvailable=!!info.confirmation_available;if(pickMessage)picker();else confirmation(info);
 }catch(error){if(alive())dialog.querySelector('[role=status]').textContent='Unable to check message history. '+error.message;}
}
const dispatchOriginalJobCard=jobCard;
jobCard=function(job){
 const messages=state.dispatchTexts?.[job.id]||{};
 const counts={accepted:0,delivered:0};
 const details=Object.entries(messages).map(([event,entry])=>{
  const updated=new Date(entry.updated_at*1000);
  const timestamp=entry.updated_at>0&&Number.isFinite(updated.getTime())?` · <time datetime="${updated.toISOString()}">${esc(updated.toLocaleString())}</time>`:'';
  const issue=['failed','unknown'].includes(entry.status)&&entry.detail?`<br>${esc(entry.detail)}`:'';
  const success=entry.status==='accepted'||entry.status==='delivered';
  if(success)counts[entry.status]++;
  return `<p class="dispatchTextSummary"${success?' data-text-success':''}>${event==='scheduled'?'Confirmation text':event==='on_way'?'On-our-way text':event==='completed'?'Thank-you text':event==='canceled'?'Cancellation text':event==='custom'?'Custom text':'Preset text'}: <strong>${esc({queued:'Waiting to send',sending:'Sending',accepted:'Accepted by texting service',delivered:'Delivered',unknown:'Sending not confirmed',failed:'Not sent'}[entry.status]||entry.status)}</strong>${timestamp}${issue}</p>`;
 }).join('');
 let card=dispatchOriginalJobCard(job);
 if(job.status==='Canceled'){
  card=card.replace(/<a class="textCustomer"[^>]*>.*?<\/a>/,'');
  if(messages.canceled&&can('text_contacts'))card=card.replace('<div class="contactActions">','<div class="contactActions"><button class="dispatchResendCancellation" type="button">Text Cancellation</button>');
 }
 if(job.phone&&!job.request&&['Scheduled','Confirmed'].includes(job.status)&&can('view_schedule')&&(can('create_appointments')||can('review_requests'))){
  card=card.replace('<div class="contactActions">','<div class="contactActions"><button class="dispatchResendConfirmation" type="button">Resend confirmation</button>');
 }
 const summary=Object.entries(counts).filter(([,n])=>n).map(([status,n])=>n+' '+status).join(', ');
 const toggle=summary?`<button type="button" class="dispatchTextToggle" aria-expanded="false">Texts &middot; ${summary}</button>`:'';
 return card.replace('</article>',toggle+details+'</article>');
};
document.addEventListener('click',event=>{
 const toggle=event.target.closest('.dispatchTextToggle');
 if(toggle){
  event.stopPropagation();
  toggle.setAttribute('aria-expanded',String(toggle.getAttribute('aria-expanded')!=='true'));
  return;
 }
 const link=event.target.closest('.textCustomer,.dispatchChooseText,.dispatchResendConfirmation,.dispatchResendCancellation');if(!link)return;
 const jobId=link.closest('[data-appointment]')?.dataset.appointment;if(!jobId)return;
 event.preventDefault();event.stopPropagation();dispatchTextMessage(jobId,link.classList.contains('dispatchChooseText'),link.classList.contains('dispatchResendConfirmation')?'scheduled':link.classList.contains('dispatchResendCancellation')?'canceled':'');
},true);
new MutationObserver(()=>{if(!user||!$('auth').hidden){document.querySelector('#dispatchTextDialog')?.remove();document.querySelector('#dispatchCancellationDialog')?.close();}}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
