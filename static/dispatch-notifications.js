// Server text delivery and explicit resend confirmation. The phone compose
// fallback is never recorded as a sent message.
async function dispatchTextMessage(jobId){
 if(!user)return;
 document.querySelector('#dispatchTextDialog')?.remove();
 const account=user.name,dialog=document.createElement('dialog');dialog.id='dispatchTextDialog';
 dialog.innerHTML='<h2>Text: On Our Way</h2><p role="status">Checking message history…</p><div class="dispatchTextActions"><button type="button" data-close>Close</button></div>';
 document.body.append(dialog);dialog.showModal();
 const close=()=>{dialog.close();dialog.remove();};dialog.querySelector('[data-close]').onclick=close;dialog.addEventListener('close',()=>dialog.remove());
 const alive=()=>dialog.isConnected&&user?.name===account;
 try{
  const info=await api('dispatch-notifications/message?job_id='+encodeURIComponent(jobId));if(!alive()){close();return;}
  const last=info.latest;
  let explanation=info.pending?'An on-our-way text is already waiting to be sent. A second message will not be sent.':info.confirmation_required?(last.status==='unknown'?'A previous text may have been sent, but sending could not be confirmed. Do you want to send another message?':'An on-our-way message has already been sent to the texting service. Do you want to resend a message?'):'Send this on-our-way message to the customer?';
  if(!info.service_ready&&!info.pending)explanation+=' Mobiz is not connected yet. You can open your phone’s texting app and send it there. Operations cannot confirm whether a phone message was sent.';
  dialog.innerHTML=`<h2>${info.confirmation_required?'Send another text?':'Text: On Our Way'}</h2><p>${esc(explanation)}</p><p><strong>${esc(info.customer)}</strong> · ${esc(info.phone)}</p>${last?`<p class="dispatchTextHistory">Last message: ${esc(new Date(last.created_at*1000).toLocaleString())} · ${esc(last.status==='accepted'?'Accepted by texting service':last.status)}${last.mode==='automatic'?' · Automatic':''}</p>`:''}<blockquote>${esc(info.message)}</blockquote><p role="status" data-result></p><div class="dispatchTextActions">${info.pending?'':info.service_ready?`<button class="primary" type="button" data-send>${info.confirmation_required?'Yes, resend message':'Send message'}</button>`:`<a class="button" data-compose href="${esc(smsUrl({phone:info.phone,customer:info.customer,type:'Pickup'}).split(/([?&])body=/)[0]+(/iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)?'&':'?')+'body='+encodeURIComponent(info.message))}">${info.confirmation_required?'Yes, open texting app':'Open phone texting app'}</a>`}<button type="button" data-close>${info.pending?'Close':'No, don’t send'}</button></div>`;
  dialog.querySelector('[data-close]').onclick=close;
  dialog.querySelector('[data-compose]')?.addEventListener('click',()=>{dialog.querySelector('[data-result]').textContent='Finish sending in your texting app. Operations has not marked this message as sent.';});
  const send=dialog.querySelector('[data-send]');
  // Keep this key through a lost response/retry so it cannot send twice.
  const requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
  if(send)send.onclick=async()=>{
   send.disabled=true;const result=dialog.querySelector('[data-result]');result.textContent='Submitting message…';
   try{const sent=await api('dispatch-notifications/send',{job_id:jobId,revision:info.revision,request_id:requestId,resend:info.confirmation_required,confirm_id:info.confirm_id});if(!alive())return;
    result.textContent=sent.message.status==='queued'?'Message queued. It will be sent by the Operations server.':sent.message.status==='accepted'?'Message accepted by the texting service.':sent.message.detail||'Message status: '+sent.message.status;dialog.querySelector('[data-close]').textContent='Close';
   }catch(error){if(alive()){result.textContent=error.message;send.disabled=false;}}
  };
  dialog.querySelector('[data-close]').focus();
 }catch(error){if(alive())dialog.querySelector('[role=status]').textContent='Unable to check message history. '+error.message;}
}
const dispatchOriginalJobCard=jobCard;
jobCard=function(job){
 const messages=state.dispatchTexts?.[job.id]||{};
 const details=Object.entries(messages).map(([event,entry])=>`<p class="dispatchTextSummary">${event==='on_way'?'On-our-way text':'Thank-you text'}: <strong>${esc({queued:'Waiting to send',sending:'Sending',accepted:'Accepted by texting service',delivered:'Delivered',unknown:'Sending not confirmed',failed:'Not sent'}[entry.status]||entry.status)}</strong>${entry.detail?`<br>${esc(entry.detail)}`:''}</p>`).join('');
 return dispatchOriginalJobCard(job).replace('</article>',details+'</article>');
};
document.addEventListener('click',event=>{
 const link=event.target.closest('.textCustomer');if(!link)return;
 const jobId=link.closest('[data-appointment]')?.dataset.appointment;if(!jobId)return;
 event.preventDefault();event.stopPropagation();dispatchTextMessage(jobId);
},true);
new MutationObserver(()=>{if(!user||!$('auth').hidden)document.querySelector('#dispatchTextDialog')?.remove();}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
