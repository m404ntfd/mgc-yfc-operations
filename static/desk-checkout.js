// Touchscreen checkout. All financial saves retain server idempotency and revision checks.
const checkoutStore=()=>decodeURIComponent(stores_id_js());
async function checkoutQuery(path){return api('pos/'+path+'?store_id='+encodeURIComponent(checkoutStore())+'&device='+encodeURIComponent(await retailDevice()));}
function checkoutClose(d){for(const f of d.querySelectorAll('form'))changedForms.delete(f);d.close();d.remove();}
function checkoutError(d,e){d.querySelector('.flowError').textContent=e.message||String(e);}
function checkoutCashDue(amount,settings=posCurrent?.settings){return settings?.cash_rounding==='nearest5'&&settings?.cash_rounding_basis==='total'?Math.round(amount/5)*5:amount;}
// Receipt presentation keeps the recorded net values unchanged.
function checkoutView(s,method='cash'){
 const original=s.original_lines||s.reward_original||s.lines;
 const lines=s.lines.map((l,i)=>{const old=original[i]||l,raw=old.tag_original||old,base=raw.regular_subtotal??raw.subtotal,change=l.subtotal-old.subtotal,tag=old.tag?.discount||0,details=[];
 if((raw.regular_subtotal??raw.subtotal)>raw.subtotal)details.push('Promotion: saved '+posMoney(raw.regular_subtotal-raw.subtotal));
 if(tag)details.push(old.tag.name+' tag: saved '+posMoney(tag));
 if(change<0)details.push((s.adjustment?(s.adjustment.index==null?'Transaction discount':'Item discount'):'Loyalty reward')+': saved '+posMoney(-change));
 return {...l,gross:base,savings:change>0?Math.max(0,base-old.subtotal):Math.max(0,base-l.subtotal),surcharge:Math.max(0,change),discountNote:details.join(' · ')};});
 const paid=(s.payments||[]).reduce((n,p)=>n+p.amount,0),balance=Math.max(0,s.total-paid),rounding=s.method?(s.cash_rounding||0):method==='cash'?checkoutCashDue(balance,s.settings)-balance:0;
 return {lines,gross:lines.reduce((n,l)=>n+l.gross,0),discount:lines.reduce((n,l)=>n+l.savings,0),surcharge:lines.reduce((n,l)=>n+l.surcharge,0),paid,balance,rounding,total:s.total+rounding,due:s.method?0:balance+rounding};
}
function checkoutLineNote(s,l,i){return [flowLineDetails(l),checkoutView(s).lines[i]?.discountNote].filter(Boolean).join(' · ');}
function checkoutTotals(s,paid=false,method='cash'){
 const v=checkoutView(s,method),row=(label,value)=>`<dt>${label}</dt><dd>${value}</dd>`;
 return `<dl class="checkoutTotals">${row('Subtotal before discounts',posMoney(v.gross))}${v.discount?row('Total discounts','−'+posMoney(v.discount)):''}${v.surcharge?row('Surcharges',posMoney(v.surcharge)):''}${row('Tax',posMoney(s.tax))}${row('Calculated total',posMoney(s.total))}${(method==='cash'||paid&&s.method!=='store_credit')?row('Cash rounding',signedMoney(v.rounding)):''}${row('<strong>Total</strong>','<strong>'+posMoney(v.total)+'</strong>')}${(s.payments||[]).map(p=>row((p.method==='cash'?'Cash':'Store credit')+' applied'+(p.account_name?' · '+esc(p.account_name):''),posMoney(p.amount))).join('')}${!s.payments?.length&&paid&&s.store_credit?row('Store credit',posMoney(s.store_credit)):''}${!paid?row('<strong>Balance due'+(method==='cash'?' · Cash':'')+'</strong>','<strong>'+posMoney(v.due)+'</strong>'):row('Cash tendered',posMoney(s.tender||0))+row('<strong>Change</strong>','<strong>'+posMoney(s.change||0)+'</strong>')}</dl>`;
}
function checkoutPaper(s,paid=false){
 const design=s.receipt_design||{};
 return `${receiptDesignMarkup(design)}<h2>${esc(s.settings.store)}</h2><h3>${paid?'Receipt #'+s.id:'Current sale'}</h3>${paid?`<p>${esc(new Date(s.at).toLocaleString())}<br>Cashier: ${esc(s.cashier)}</p>`:''}<table><thead><tr><th>Item</th><th>Qty</th><th>Amount</th></tr></thead><tbody>${s.lines.map((l,i)=>`<tr><td>${esc(l.name)}<small>${esc(checkoutLineNote(s,l,i))}</small></td><td>${l.quantity}</td><td>${posMoney(l.subtotal)}</td></tr>`).join('')}</tbody></table>${checkoutTotals(s,paid)}<p>${esc(design.policy||'')}</p><p>${esc(design.footer||'')}</p>`;
}
function checkoutPaymentMethod(){return document.querySelector('#checkoutPaymentForm [data-method=credit][aria-pressed=true]')?'credit':'cash';}
function checkoutReceiveChoice(data){const s=checkoutRoundupState,c=data?.roundup_choice;if(s&&c&&s.cart===c.cart&&s.revision===c.revision)s.answer?.(c.yes);}
function checkoutModal(title,body){const d=flowModal(title,body);d.classList.add('checkoutDialog');return d;}
let checkoutOpening=false;
let checkoutRoundupState=null;
const checkoutRoundupDeclined=new Map();
function checkoutRoundupPalette(d){
 const style=getComputedStyle(d),yes=getComputedStyle(d.querySelector('#checkoutRoundupYes'));
 return {surface:style.backgroundColor,text:style.color,muted:getComputedStyle(d.querySelector('.roundupNote')).color,accent:yes.backgroundColor,'on-accent':yes.color,border:style.borderColor};
}
function checkoutRoundupDisplay(){
 const state=checkoutRoundupState;
 if(!state||!state.dialog.isConnected||state.cart!==posCurrent?.id||state.revision!==posCurrent?.revision)return null;
 return {revision:state.revision,theme:checkoutRoundupPalette(state.dialog)};
}
async function checkoutRoundup(){
 const cart=structuredClone(posCurrent),amount=(100-cart.total%100)%100;
 if(cart.payments?.length||!amount||cart.total<=0||cart.lines.some(l=>l.donation)||checkoutRoundupDeclined.get(cart.id)===cart.revision)return true;
 const {settings}=await api('pos/thrift-config');if(!settings.donations)return true;
 return new Promise(resolve=>{
  const d=checkoutModal('Ask about rounding up for Youth for Christ',`<div class="roundupScene" aria-hidden="true"><i class="roundupSun"></i><i class="roundupWave one"></i><i class="roundupWave two"></i></div><div class="roundupContent"><p class="roundupEyebrow">A LITTLE CHANGE. A LASTING IMPACT.</p><p class="roundupQuestion">Would you like to round up to the next dollar to support the ministry of Youth for Christ?</p><div class="roundupAmounts"><div><span>Donation</span><strong>+${posMoney(amount)}</strong></div><div><span>Total with donation</span><strong>${posMoney(cart.total+amount)}</strong></div></div><p class="roundupNote">Optional donation · Added only with the customer’s permission.</p><div class="roundupActions"><button type="button" class="primary" id="checkoutRoundupYes">Yes, round up <span>+${posMoney(amount)}</span></button><button type="button" id="checkoutRoundupNo">No</button></div></div>`);
  d.classList.add('roundupDialog');d.setAttribute('aria-labelledby','checkoutRoundupTitle');d.querySelector('h2').id='checkoutRoundupTitle';d.querySelector('h2').tabIndex=-1;d.querySelector('h2').focus();
  let busy=false,settled=false;
  const pending=()=>sessionStorage.getItem('retail-save:'+user.name+':checkout-roundup-answer');
  const finish=proceed=>{if(settled)return;settled=true;checkoutRoundupState=null;checkoutClose(d);customerDisplaySync();resolve(proceed);};
  async function answer(yes){
   if(busy||settled)return;busy=true;
   try{const result=await retailSave('checkout-roundup-answer',{cart:cart.id,revision:cart.revision,yes});posCurrent=result.cart;if(!result.roundup_yes)checkoutRoundupDeclined.set(cart.id,cart.revision);posRender();finish(true);}
   catch(error){checkoutError(d,error);}
   finally{busy=false;const saved=pending();if(saved){const yes=JSON.parse(JSON.parse(saved).payload).yes;d.querySelector('#checkoutRoundupYes').disabled=!yes;d.querySelector('#checkoutRoundupNo').disabled=yes;}}
  }
  checkoutRoundupState={dialog:d,cart:cart.id,revision:cart.revision,answer};customerDisplaySync();
  d.beforeDismiss=()=>{if(busy||pending()){checkoutError(d,Error('The round-up choice is unconfirmed. Select the same answer again to check it.'));return false;}return true;};
  d.onDismiss=()=>finish(false);
  d.querySelector('#checkoutRoundupNo').onclick=()=>answer(false);
  d.querySelector('#checkoutRoundupYes').onclick=()=>answer(true);
 });
}
async function checkoutPayment(){
 if(checkoutOpening||document.querySelector('#checkoutPaymentForm'))return;checkoutOpening=true;
 try{
  for(let i=0;i<400&&(posBusy||writeCount||flowProductStarting);i++)await new Promise(resolve=>setTimeout(resolve,50));
  if(posBusy||writeCount||flowProductStarting)return posMessage('Please wait for the current item to finish saving.');
  if(!navigationAllowed())return;
  if(!posCurrent?.lines.length||posCurrent.held)return posMessage('Select a product or find a saved sale first.');
  if(unfinished())return posMessage('Finish or clear the current entry before taking payment.');
  if(await checkoutRoundup())await checkoutPaymentForm();
 }catch(error){posMessage(error.message);}finally{checkoutOpening=false;}
}
async function checkoutAccountPicker(accounts,selected){
 return new Promise(resolve=>{
 const d=checkoutModal('Choose a store-credit account',`<label>Search by account, customer or employee<input id="checkoutAccountSearch" type="search" autocomplete="off" placeholder="Name, account number or contact"></label><div id="checkoutAccountList" class="checkoutList" role="listbox" aria-label="Store-credit accounts"></div><div class="checkoutFooter"><button type="button" class="primary" id="checkoutAccountOkay" disabled>Okay</button><button type="button" id="checkoutAccountCancel">Cancel</button></div>`);
 d.classList.add('checkoutAccountDialog');let choice=accounts.find(a=>a.id===selected?.id&&a.active&&a.balance>0)||null,done=false;
 function finish(value){if(done)return;done=true;checkoutClose(d);resolve(value);}
 d.onDismiss=()=>finish(null);d.querySelector('#checkoutAccountCancel').onclick=()=>finish(null);
 function render(){const q=d.querySelector('input').value.trim().toLocaleLowerCase();d.querySelector('#checkoutAccountList').innerHTML=accounts.filter(a=>[a.name,a.account_name,a.employee_name,a.customer_name,a.code,a.contact,a.kind].filter(Boolean).join(' ').toLocaleLowerCase().includes(q)).map(a=>`<button type="button" role="option" aria-selected="${choice?.id===a.id}" data-credit-account="${a.id}" ${!a.active||a.balance<=0?'disabled':''}><strong>${esc(a.name)}</strong><small>${esc(a.code)} · ${esc(a.kind==='employee'?'Employee':'Customer')} · ${posMoney(a.balance)}${!a.active?' · Inactive':''}</small></button>`).join('')||'<p>No matching accounts.</p>';d.querySelector('#checkoutAccountOkay').disabled=!choice;}
 d.querySelector('input').oninput=render;d.querySelector('#checkoutAccountList').onclick=e=>{const b=e.target.closest('[data-credit-account]');if(!b||b.disabled)return;choice=accounts.find(a=>a.id===Number(b.dataset.creditAccount));render();};
 d.querySelector('#checkoutAccountOkay').onclick=()=>{if(choice)finish(choice);};render();d.querySelector('input').focus();
 });
}
async function checkoutPaymentForm(){
 if(!navigationAllowed())return;
 if(!posCurrent?.lines.length||posCurrent.held){posMessage('Select a product or find a saved sale first.');return;}
 if(unfinished()){posMessage('Finish or clear the current entry before taking payment.');return;}
 let cart=structuredClone(posCurrent),method='cash',accounts=[],selected=null,busy=false,completed=false,tenderDigits='';
 const d=checkoutModal('Apply payment to transaction',`<div class="checkoutSplit"><section class="checkoutPaper">${checkoutPaper(cart)}</section><section class="checkoutControls"><form id="checkoutPaymentForm"><div class="checkoutAmounts"><label>Amount due<output id="checkoutDue"></output></label><label>Amount tendered<input id="checkoutTender" name="tender" type="text" inputmode="numeric" autocomplete="off" aria-label="Amount tendered"></label><label>Change<output id="checkoutChange"></output></label></div><p id="checkoutRounding"></p><div class="checkoutMethods"><button type="button" data-method="cash" aria-pressed="true">Cash</button><button type="button" data-method="card" disabled title="Credit cards will be added in future updates.">Credit Card<small>Coming in a future update</small></button><button type="button" data-method="credit" ${can('use_store_credit')?'':'disabled'} aria-pressed="false">Store credit</button></div><section id="checkoutCredit" hidden><strong>Store-credit account</strong><div class="checkoutSelectedAccount"><span id="checkoutAccountName">No account selected</span><button type="button" id="checkoutAccountChange">Change</button></div><p id="checkoutCreditBalance"></p></section><div class="checkoutKeys"><div class="checkoutQuick"><strong>Quick tender</strong><button type="button" data-tender="exact">Exact amount</button>${[500,1000,2000,5000,10000].map(n=>`<button type="button" data-tender="${n}">${posMoney(n)}</button>`).join('')}</div><div class="checkoutNumberPad">${['1','2','3','4','5','6','7','8','9','clear','0','back'].map(k=>`<button type="button" data-money-key="${k}">${k==='clear'?'Clear':k==='back'?'⌫':k}</button>`).join('')}</div></div><p>Enter digits as cents: 1000 = $10.00. Apply part of the balance to split payments.</p><p id="checkoutApplied" role="status"></p><div class="checkoutFooter"><button class="primary" id="checkoutComplete" type="submit">Okay · Apply payment</button><button type="button" id="checkoutCancel">Cancel</button></div></form></section></div>`);
 const form=d.querySelector('form'),tender=d.querySelector('#checkoutTender');
 const pending=()=>sessionStorage.getItem('retail-save:'+user.name+':'+(method==='credit'?'credit':'cash'));
 const touch=()=>changedForms.set(form,snapshot(form));
 const remaining=()=>checkoutView(cart,method).balance;
 const due=()=>method==='credit'?remaining():checkoutCashDue(remaining(),cart.settings);
 const available=()=>selected?selected.balance-(cart.training?(cart.payments||[]).filter(p=>p.account===selected.id).reduce((n,p)=>n+p.amount,0):0):0;
 function focusTender(select=false){if(!d.isConnected||!d.open||busy||tender.disabled)return;tender.focus({preventScroll:true});if(select)tender.select();else tender.setSelectionRange(tender.value.length,tender.value.length);}
 function render(){
 const amount=Number(tenderDigits||0),rounding=method==='cash'?due()-remaining():0;
 tender.value=(amount/100).toFixed(2);d.querySelector('#checkoutDue').textContent=posMoney(due());d.querySelector('#checkoutChange').textContent=posMoney(method==='cash'?Math.max(0,amount-due()):0);
 d.querySelector('#checkoutRounding').textContent=`Calculated total ${posMoney(cart.total)} · Already paid ${posMoney(checkoutView(cart).paid)}${method==='cash'?' · Cash rounding '+signedMoney(rounding):' · Store credit uses the exact remaining balance'}`;
 d.querySelector('#checkoutCredit').hidden=method!=='credit';d.querySelectorAll('[data-method]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.method===method));
 d.querySelector('#checkoutAccountName').textContent=selected?selected.name+' · '+selected.code:'No account selected';d.querySelector('#checkoutCreditBalance').textContent=selected?'Available: '+posMoney(available()):'';
 d.querySelector('#checkoutComplete').textContent=busy?'Please wait…':pending()?'Retry / check this payment':amount>=due()?'Okay · Complete payment':'Okay · Apply partial payment';d.querySelector('#checkoutComplete').disabled=busy;
 d.querySelector('.checkoutPaper').innerHTML=checkoutPaper(cart).replace(/<dl class="checkoutTotals">[\s\S]*?<\/dl>/,checkoutTotals(cart,false,method));
 }
 function editDigit(k){if(busy||pending())return;if(k==='clear')tenderDigits='';else if(k==='back')tenderDigits=tenderDigits.slice(0,-1);else if(tenderDigits.length<9)tenderDigits=(tenderDigits+k).replace(/^0+(?=\d)/,'');touch();render();}
 tender.onkeydown=e=>{if(e.ctrlKey||e.metaKey||e.key==='Tab'||e.key==='Enter')return;if(/^\d$/.test(e.key)||['Backspace','Delete','.'].includes(e.key)){e.preventDefault();if(tender.selectionStart===0&&tender.selectionEnd===tender.value.length)tenderDigits='';if(e.key!=='.')editDigit(e.key==='Backspace'?'back':e.key==='Delete'?'clear':e.key);}};
 tender.oninput=()=>{tenderDigits=tender.value.replace(/\D/g,'').slice(0,9);touch();render();};
 tender.onpaste=e=>{e.preventDefault();const v=e.clipboardData.getData('text').trim();if(/^\$?\d+(\.\d{1,2})?$/.test(v)){tenderDigits=String(v.includes('.')?Math.round(Number(v.replace('$',''))*100):Number(v.replace('$','')));touch();render();}};
 d.querySelectorAll('[data-money-key]').forEach(b=>b.onclick=()=>{editDigit(b.dataset.moneyKey);focusTender();});
 d.querySelectorAll('[data-tender]').forEach(b=>b.onclick=()=>{if(busy||pending())return;tenderDigits=String(b.dataset.tender==='exact'?(method==='credit'?Math.min(available(),due()):due()):Number(b.dataset.tender));touch();render();focusTender(true);});
 async function chooseAccount(){if(busy||pending())return;busy=true;render();try{accounts=(await api('pos/accounts')).accounts;const chosen=await checkoutAccountPicker(accounts,selected);if(chosen){selected=chosen;method='credit';tenderDigits=String(Math.min(available(),remaining()));touch();}}catch(e){checkoutError(d,e);}finally{busy=false;render();customerDisplaySync();focusTender(true);}}
 d.querySelector('#checkoutAccountChange').onclick=chooseAccount;
 d.querySelectorAll('[data-method]').forEach(b=>b.onclick=()=>{if(busy||pending()||b.dataset.method==='card')return;if(b.dataset.method==='credit')return chooseAccount();method='cash';tenderDigits='';touch();render();customerDisplaySync();focusTender(true);});
 d.beforeDismiss=()=>{if(busy||pending()){checkoutError(d,Error('Payment status is unconfirmed. Retry this same payment to check it before closing.'));return false;}return true;};
 d.onDismiss=()=>{customerDisplaySync();};d.querySelector('#checkoutCancel').onclick=()=>d.querySelector('.flowClose').click();
 form.onsubmit=async e=>{e.preventDefault();if(busy||completed)return;try{
 const received=Number(tenderDigits||0);
 if(method==='credit'&&(!selected||received<=0||received>Math.min(available(),remaining())))throw Error('Choose an account and an amount within its available balance and the remaining balance.');
 if(method==='cash'&&received<=0&&due()>0)throw Error('Enter the cash amount received.');
 busy=true;render();d.querySelector('.flowError').textContent='';
 const payload={cart:cart.id,revision:cart.revision,partial:true,tender:method==='cash'?received:0,...(method==='credit'?{account:selected.id,account_revision:selected.revision,amount:received}:{})};
 const result=await retailSave(method==='credit'?'credit':'cash',payload);changedForms.delete(form);
 if(result.cart){cart=result.cart;posCurrent=cart;posRender();tenderDigits='';method='cash';selected=null;d.querySelector('#checkoutApplied').textContent='Payment recorded: '+posMoney(result.payment.amount)+'. Choose a method for the remaining balance.';customerDisplaySync();}
 else{completed=true;checkoutClose(d);posCurrent=null;sessionStorage.removeItem('yfc-pos-selected:'+user.name);$('posCash').reset();changedForms.delete($('posCash'));await posLoad();posReceipt(result.sale,true);posMessage('Payment recorded. Receipt #'+result.sale.id);await pickupAfterPayment(result.sale);}
 }catch(error){checkoutError(d,error);}finally{busy=false;if(d.isConnected){const locked=!!pending();for(const el of form.querySelectorAll('input,select,button:not(#checkoutComplete)'))el.disabled=locked||el.dataset.method==='card'||(el.dataset.method==='credit'&&!can('use_store_credit'));render();if(!locked)focusTender(true);}}};
 render();focusTender(true);customerDisplaySync();
 let opening=true;d.addEventListener('pointerdown',()=>opening=false,{capture:true,once:true});d.addEventListener('keydown',()=>opening=false,{capture:true,once:true});requestAnimationFrame(()=>{if(opening&&method==='cash'&&(document.activeElement===document.body||d.contains(document.activeElement)))focusTender(!tenderDigits);});
}

async function checkoutFind(){
 if(unfinished()){posMessage('Finish or clear the current entry before finding a sale.');return;}
 const d=checkoutModal('Find a saved transaction','<label>Search saved sales<input id="checkoutFindSearch" placeholder="Item, cashier or sale number"></label><div id="checkoutSaved" class="checkoutList"></div><div class="checkoutFooter"><button type="button" class="primary" id="checkoutResume" disabled>Okay · Open transaction</button><button type="button" id="checkoutFindClose">Close</button></div>');
 let chosen=null,busy=false;
 d.querySelector('#checkoutFindClose').onclick=()=>d.querySelector('.flowClose').click();
 try{const data=await checkoutQuery('held-sales');const render=()=>{const q=d.querySelector('input').value.toLowerCase();d.querySelector('#checkoutSaved').innerHTML=data.carts.filter(c=>(c.id+' '+c.employee+' '+c.lines.map(l=>l.name).join(' ')).toLowerCase().includes(q)).map(c=>`<button type="button" data-saved-sale="${c.id}" aria-pressed="${c.id===chosen?.id}" ${c.employee!==user.name?'disabled':''}><strong>${esc(c.lines[0]?.name||'Empty transaction')} · ${posMoney(c.total)}</strong><small>#${esc(c.id.slice(0,6))} · ${esc(c.employee)} · ${esc(c.terminal||'')} · ${c.held?'Pay later':'Saved'}${c.employee!==user.name?' · Transfer in OFFICE required':''}</small></button>`).join('')||'<p>No matching saved transactions.</p>';};
 d.querySelector('#checkoutFindSearch').oninput=render;d.querySelector('#checkoutSaved').onclick=e=>{const b=e.target.closest('[data-saved-sale]');if(!b||busy)return;chosen=data.carts.find(c=>c.id===b.dataset.savedSale);d.querySelector('#checkoutResume').disabled=false;render();};render();
 d.beforeDismiss=()=>!busy;
 d.querySelector('#checkoutResume').onclick=async()=>{if(!chosen||busy)return;try{busy=true;const result=await retailSave('resume',{cart:chosen.id,revision:chosen.revision});posCurrent=result.cart;checkoutClose(d);$('posReceipt').hidden=true;$('posPrint').hidden=true;await posLoad();posMessage('Saved transaction reopened.');}catch(e){checkoutError(d,e);}finally{busy=false;}};
 }catch(e){checkoutError(d,e);}
}
async function checkoutAdjustments(){
 if(!posCurrent?.lines.length){posMessage('Add items before applying a discount or surcharge.');return;}
 if(unfinished()){posMessage('Finish or clear the current entry first.');return;}
 const cart=structuredClone(posCurrent),d=checkoutModal('Discounts/ Surcharges','<div id="checkoutAdjustments"></div>');
 try{const {settings}=await checkoutQuery('checkout-settings');d.querySelector('#checkoutAdjustments').innerHTML=`<label>Item to adjust<select id="checkoutAdjustItem">${cart.lines.map((l,i)=>`<option value="${i}">${esc(l.name)} · ${posMoney(l.subtotal)}</option>`).join('')}</select></label>${['discount','surcharge'].map(mode=>`<section class="checkoutAdjustmentSection ${mode}"><h3>${mode==='discount'?'Discounts':'Surcharges'}</h3><div class="checkoutAdjustmentColumns">${['item','transaction'].map(scope=>`<div><h4>${scope==='item'?'Individual item':'Whole transaction'}</h4><div class="checkoutPresetTiles">${settings.presets.filter(p=>p.mode===mode&&p.scope===scope).map(p=>`<button type="button" data-checkout-preset="${esc(p.id)}">${esc(p.name)}<small>${p.kind==='percent'?(p.value/100)+'%':posMoney(p.value)}</small></button>`).join('')||'<p>No buttons configured in OFFICE.</p>'}</div></div>`).join('')}</div></section>`).join('')}<p>Applying a choice replaces the previous manual adjustment. Existing approval and discount limits still apply.</p>${cart.adjustment&&can('approve_pos_adjustments')?'<button type="button" id="checkoutRestore">Restore original prices</button>':''}`;
 let busy=false;d.beforeDismiss=()=>!busy;
 const apply=async(preset)=>{if(busy)return;try{busy=true;const data=preset?{preset:preset.id,settings_revision:settings.revision,index:preset.scope==='item'?Number(d.querySelector('select').value):null}:{mode:'discount',amount:0,index:null,reason:'Restore original prices'};const result=await retailSave('adjustment-request',{cart:cart.id,revision:cart.revision,...data});if(result.cart)posCurrent=result.cart;checkoutClose(d);await posLoad();posMessage(result.approval?'Adjustment sent to a manager for approval.':'Adjustment applied.');}catch(e){checkoutError(d,e);}finally{busy=false;}};
 d.querySelectorAll('[data-checkout-preset]').forEach(b=>b.onclick=()=>apply(settings.presets.find(p=>p.id===b.dataset.checkoutPreset)));d.querySelector('#checkoutRestore')?.addEventListener('click',()=>apply(null));
 }catch(e){checkoutError(d,e);}
}
async function checkoutCancelSale(){
 if(!posCurrent||unfinished()){posMessage('Finish or clear the current entry before canceling the sale.');return;}
 const cart=structuredClone(posCurrent),d=checkoutModal('Cancel sale','<p>Select the reason to cancel this sale.</p><div id="checkoutCancelChoices" class="checkoutCancelReasons"></div>');
 try{const {settings}=await checkoutQuery('checkout-settings');let busy=false;d.beforeDismiss=()=>!busy;d.querySelector('#checkoutCancelChoices').innerHTML=settings.reasons.map(r=>`<button type="button" data-cancel-reason="${esc(r.id)}">${esc(r.name)}</button>`).join('')||'<p>No cancellation reasons are configured. Ask a manager to add them in OFFICE.</p>';
 d.querySelectorAll('[data-cancel-reason]').forEach(b=>b.onclick=async()=>{if(busy)return;try{busy=true;await retailSave('discard',{cart:cart.id,revision:cart.revision,reason_id:b.dataset.cancelReason,settings_revision:settings.revision});posCurrent=null;sessionStorage.removeItem('yfc-pos-selected:'+user.name);checkoutClose(d);await posLoad();posMessage('Sale canceled.');}catch(e){checkoutError(d,e);}finally{busy=false;}});
 }catch(e){checkoutError(d,e);}
}
async function checkoutReceipts(){
 if(unfinished()){posMessage('Finish or clear the current entry before opening receipts.');return;}
 const d=checkoutModal('Print receipts · Today','<div class="checkoutSplit"><section id="checkoutReceiptPreview" class="checkoutPaper"><p>Select a completed transaction.</p></section><section class="checkoutControls"><label>Search today’s receipts<input id="checkoutReceiptSearch" placeholder="Receipt number, item or cashier"></label><div id="checkoutReceiptList" class="checkoutList"></div><div class="checkoutFooter"><button type="button" id="checkoutReceiptPrint" disabled>Print receipt</button><button type="button" id="checkoutReceiptEmail" disabled>Email receipt</button><button type="button" id="checkoutReceiptClose">Close</button></div></section></div>');
 let selected=null;d.querySelector('#checkoutReceiptClose').onclick=()=>d.querySelector('.flowClose').click();
 try{const data=await checkoutQuery('today-receipts');const render=()=>{const q=d.querySelector('input').value.toLowerCase();d.querySelector('#checkoutReceiptList').innerHTML=data.sales.filter(s=>(s.id+' '+s.cashier+' '+s.lines.map(l=>l.name).join(' ')).toLowerCase().includes(q)).map(s=>`<button type="button" data-checkout-receipt="${s.id}" aria-pressed="${s.id===selected?.id}"><strong>#${s.id} · ${posMoney(s.total+(s.cash_rounding||0))}</strong><small>${esc(new Date(s.at).toLocaleTimeString())} · ${esc(s.cashier)} · ${esc(s.method.replaceAll('_',' '))}</small></button>`).join('')||'<p>No completed transactions for this store today.</p>';};d.querySelector('input').oninput=render;render();
 d.querySelector('#checkoutReceiptList').onclick=e=>{const b=e.target.closest('[data-checkout-receipt]');if(!b)return;selected=data.sales.find(s=>String(s.id)===b.dataset.checkoutReceipt);d.querySelector('#checkoutReceiptPreview').innerHTML=checkoutPaper(selected,true);d.querySelector('#checkoutReceiptPrint').disabled=false;d.querySelector('#checkoutReceiptEmail').disabled=!!selected.training;render();};
 d.querySelector('#checkoutReceiptPrint').onclick=()=>{if(!selected)return;deskPrintReceipt(selected);};
 d.querySelector('#checkoutReceiptEmail').onclick=()=>{if(!selected)return;const mail=checkoutModal('Email receipt #'+selected.id,'<form id="checkoutEmailForm"><label>Customer email<input type="email" name="email" required autocomplete="off"></label><p>A receipt will be sent using the Gmail account configured in OFFICE.</p><button class="primary">Send receipt</button></form>');let busy=false;mail.beforeDismiss=()=>!busy;mail.querySelector('form').onsubmit=async e=>{e.preventDefault();if(busy)return;try{busy=true;await retailSave('email-receipt',{sale:selected.id,email:e.target.elements.email.value,store_id:checkoutStore()});changedForms.delete(e.target);checkoutClose(mail);d.querySelector('.flowError').textContent='Receipt email queued for delivery.';}catch(error){checkoutError(mail,error);}finally{busy=false;}};};
 }catch(e){checkoutError(d,e);}
}

async function checkoutOffice(){
 if(!navigationAllowed()||unfinished()){posMessage('Save or discard the current form first.');return;}
 const {settings}=await checkoutQuery('checkout-settings');
 const d=checkoutModal('Checkout buttons & cancellation reasons',`<p>${esc(posOverview?.settings.store||'Selected store')} · Changes apply to this store’s registers.</p><nav class="checkoutEditorTabs"><button type="button" data-checkout-edit="presets">Discounts/ Surcharges</button><button type="button" data-checkout-edit="reasons">Cancellation reasons</button></nav><div id="checkoutEditor"></div><div class="checkoutFooter"><button type="button" class="primary" id="checkoutSettingsSave">Save checkout settings</button><button type="button" id="checkoutSettingsCancel">Discard & close</button></div>`);
 let section='presets',selected=null,dirty=false,busy=false;const draft=structuredClone(settings);const draftGuard=document.createElement('form');draftGuard.hidden=true;d.append(draftGuard);const markDirty=()=>{dirty=true;changedForms.set(draftGuard,'checkout choices');};
 function render(){const presets=section==='presets';d.querySelector('#checkoutEditor').innerHTML=`<form id="checkoutChoiceForm"><label>Name<input name="name" maxlength="100" required></label>${presets?'<div class="checkoutEditorFields"><label>Type<select name="mode"><option value="discount">Discount</option><option value="surcharge">Surcharge</option></select></label><label>Applies to<select name="scope"><option value="item">Individual item</option><option value="transaction">Whole transaction</option></select></label><label>Value type<select name="kind"><option value="percent">Percent</option><option value="fixed">Fixed amount ($)</option></select></label><label>Value<input name="value" type="number" min="0.01" max="100000" step="0.01" required></label></div>':''}<button type="submit" class="primary">${selected?'Update choice':'Add'}</button><button type="button" id="checkoutChoiceNew">Clear / new</button></form><div class="checkoutList">${draft[section].map(x=>`<button type="button" data-choice="${esc(x.id)}" aria-pressed="${x.id===selected}"><strong>${esc(x.name)}</strong>${presets?`<small>${esc(x.mode)} · ${esc(x.scope)} · ${x.kind==='percent'?(x.value/100)+'%':posMoney(x.value)}</small>`:''}</button>`).join('')}</div><div class="checkoutFooter"><button type="button" id="checkoutChoiceEdit" ${selected?'':'disabled'}>✎ Edit</button><button type="button" id="checkoutChoiceCopy" ${selected?'':'disabled'}>×2 Copy</button><button type="button" id="checkoutChoiceDelete" ${selected?'':'disabled'}>🗑 Delete</button></div>`;
 const f=d.querySelector('#checkoutChoiceForm');const fill=()=>{const x=draft[section].find(x=>x.id===selected);if(!x)return;f.elements.name.value=x.name;if(presets){for(const key of ['mode','scope','kind'])f.elements[key].value=x[key];f.elements.value.value=(x.value/100).toFixed(2);}f.querySelector('button').textContent='Update choice';};
 f.onsubmit=e=>{e.preventDefault();if(!f.reportValidity())return;d.querySelector('.flowError').textContent='';const data=Object.fromEntries(new FormData(f));const x={id:selected||flowId(),name:data.name.trim(),...(presets?{mode:data.mode,scope:data.scope,kind:data.kind,value:Math.round(Number(data.value)*100)}:{})};if(presets&&data.kind==='percent'&&x.value>10000){checkoutError(d,Error('Percent must be at most 100.'));return;}if(!x.name){checkoutError(d,Error('Enter a name for the checkout choice.'));return;}const i=draft[section].findIndex(x=>x.id===selected);if(i>=0)draft[section][i]=x;else draft[section].push(x);changedForms.delete(f);markDirty();selected=null;render();};
 const discardEntry=()=>!changedForms.has(f)||confirm('Discard the unfinished choice?');
 d.querySelectorAll('[data-choice]').forEach(b=>b.onclick=()=>{if(!discardEntry())return;changedForms.delete(f);selected=b.dataset.choice;render();});
 d.querySelector('#checkoutChoiceEdit').onclick=fill;
 d.querySelector('#checkoutChoiceNew').onclick=()=>{if(!discardEntry())return;changedForms.delete(f);selected=null;render();};
 d.querySelector('#checkoutChoiceCopy').onclick=()=>{if(!discardEntry())return;const x=draft[section].find(x=>x.id===selected);draft[section].push({...x,id:flowId(),name:x.name+' copy'});markDirty();changedForms.delete(f);selected=null;render();};
 d.querySelector('#checkoutChoiceDelete').onclick=()=>{if(!discardEntry()||!confirm('Remove this checkout choice? Past transactions remain unchanged.'))return;draft[section]=draft[section].filter(x=>x.id!==selected);markDirty();changedForms.delete(f);selected=null;render();};
 }
 d.beforeDismiss=()=>!busy&&(!(dirty||changedForms.has(d.querySelector('#checkoutChoiceForm')))||confirm('Discard these unsaved checkout settings?'));
 d.querySelectorAll('[data-checkout-edit]').forEach(b=>b.onclick=()=>{const f=d.querySelector('#checkoutChoiceForm');if(changedForms.has(f)&&!confirm('Discard the unfinished choice?'))return;changedForms.delete(f);section=b.dataset.checkoutEdit;selected=null;render();});
 d.querySelector('#checkoutSettingsCancel').onclick=()=>d.querySelector('.flowClose').click();
 d.querySelector('#checkoutSettingsSave').onclick=async()=>{if(busy)return;if(changedForms.has(d.querySelector('#checkoutChoiceForm'))){checkoutError(d,Error('Add or update the choice before saving settings.'));return;}try{busy=true;const result=await retailSave('checkout-settings-save',draft);Object.assign(draft,result.settings);dirty=false;checkoutClose(d);posMessage('Checkout choices saved for this store.');}catch(e){checkoutError(d,e);}finally{busy=false;}};render();
}
officeCards.push({section:'sales',action:'checkout-buttons',title:'Checkout buttons & cancellation reasons',description:'Configure item and transaction discounts, surcharges and reasons for canceling sales.',icon:'▦',permission:'manage_pos'});
officeNavigationGroups.splice(officeNavigationGroups.findIndex(g=>g.id==='policies')+1,0,{section:'system',id:'checkout-choices',title:'Checkout buttons',description:'Shared item and transaction choices and cancellation reasons for DESK.',actions:['checkout-buttons']});
const checkoutOriginalOfficeAction=officeAction;officeAction=async function(action){if(action==='checkout-buttons'){try{await checkoutOffice();}catch(e){posMessage(e.message);}return;}return checkoutOriginalOfficeAction(action);};

officeCards.push({section:'sales',action:'receipt-completion',title:'Receipt printing & next sale',description:'Automatic receipts and the delay before returning to a blank sale.',icon:'▤',permission:'manage_pos'});
officeNavigationGroups.find(g=>g.id==='checkout-choices').actions.push('receipt-completion');
const receiptCompletionOfficeAction=officeAction;officeAction=async function(action){
 if(action!=='receipt-completion')return receiptCompletionOfficeAction(action);
 try{
  const {settings}=await checkoutQuery('checkout-settings');
  const d=checkoutModal('Receipt printing & next sale',`<p>Receipts print automatically after payment using the register’s assigned printer. If no printer is configured, the cashier acknowledges a notice before continuing.</p><form id="receiptCompletionSettings"><label>Seconds to show the completed receipt<input name="seconds" type="number" min="1" max="300" step="1" required value="${settings.receipt_reset_seconds??5}"></label><p>Default: 5 seconds. Applies to all registers in this store. The countdown pauses while another task or pickup / delivery form is open. Completed sales remain available in Print receipts.</p><button class="primary">Save receipt timing</button></form>`);
  d.querySelector('form').onsubmit=async e=>{e.preventDefault();try{await retailSave('checkout-settings-save',{...settings,receipt_reset_seconds:Number(e.target.elements.seconds.value)});changedForms.delete(e.target);checkoutClose(d);posMessage('Receipt timing saved for this store.');}catch(error){checkoutError(d,error);}};
 }catch(error){posMessage(error.message);}
};

if(!officeMode){
 // Detached, dismissed forms cannot contain an entry the cashier can still finish.
 // Unconfirmed saves are retained separately and must never be cleared here.
 const originalUnfinished=unfinished;
 const checkoutPendingPayment=()=>user&&['cash','credit','checkout-roundup-answer'].map(action=>({action,key:'retail-save:'+user.name+':'+action})).find(x=>sessionStorage.getItem(x.key));
 unfinished=function(){for(const f of changedForms.keys())if(!f.isConnected||f.closest('dialog:not([open])'))changedForms.delete(f);return originalUnfinished()||!!checkoutPendingPayment();};
 let recovering=false;
 async function recoverCheckoutPayment(){
  const pending=checkoutPendingPayment();if(!pending||recovering||document.querySelector('#checkoutPaymentForm,#checkoutRecovery')||!kioskInfo&&kioskRequested)return;
  recovering=true;const saved=JSON.parse(sessionStorage.getItem(pending.key));
  const d=checkoutModal('Check the last payment','<div id="checkoutRecovery"><p>The last payment response was interrupted. Check its status before starting another payment.</p><button type="button" class="primary" id="checkoutRecover">Retry / check this payment</button></div>');d.beforeDismiss=()=>false;
  let busy=false;
  const complete=async result=>{sessionStorage.removeItem(pending.key);if(result.cart){posCurrent=result.cart;sessionStorage.setItem('yfc-pos-selected:'+user.name,result.cart.id);checkoutClose(d);await posLoad();posRender();posMessage(result.payment?'Partial payment confirmed. Continue paying the remaining balance.':'Round-up choice confirmed. Select Pay now to continue.');return;}posCurrent=null;sessionStorage.removeItem('yfc-pos-selected:'+user.name);checkoutClose(d);await posLoad();posReceipt(result.sale,true);posMessage('Payment confirmed. Receipt #'+result.sale.id);};
  d.querySelector('#checkoutRecover').onclick=async()=>{if(busy)return;busy=true;try{const result=await api('pos/'+pending.action,{...JSON.parse(saved.payload),request:saved.request});await complete(result);}catch(e){checkoutError(d,e);if(e.status){sessionStorage.removeItem(pending.key);d.beforeDismiss=()=>true;const close=d.querySelector('#checkoutRecover');close.textContent='Close · Return to sale';close.onclick=async()=>{checkoutClose(d);await posLoad();};}}finally{busy=false;recovering=false;}};
  try{const status=await api('pos/checkout-payment-status?request='+encodeURIComponent(saved.request));if(status.confirmed)await complete(status.result);}catch(e){checkoutError(d,e);}finally{recovering=false;}
 }
 const checkoutLoad=posLoad;posLoad=async function(...args){const result=await checkoutLoad(...args);setTimeout(()=>recoverCheckoutPayment().catch(e=>posMessage(e.message)),0);return result;};
 const oldExit=window.showPosKioskExit;
 function exitReason(){
  unfinished();
  if(writeCount||posBusy||kioskBusy)return 'A save is still running. Wait for it to finish, then select Exit POS again.';
  if(posPending)return 'A transaction has an unconfirmed save. Keep working, then select Retry / check status before exiting.';
  const pending=checkoutPendingPayment()?.key;
  if(pending)return 'The last '+pending.split(':').pop().replaceAll('-',' ')+' is unconfirmed. Reopen that action and retry the unchanged entry before exiting.';
  const f=[...changedForms.keys()][0];if(f)return 'There is an unfinished '+(f.closest('dialog')?.querySelector('h2')?.textContent||f.querySelector('h2,h3')?.textContent||'entry')+'. Keep working to save or cancel it.';
  return 'Finish or cancel the open task before exiting.';
 }
 window.showPosKioskExit=()=>{oldExit();if(unfinished())$('posExitError').textContent=exitReason();};kioskExitButton.onclick=window.showPosKioskExit;
 const originalExitSubmit=$('posExitForm').onsubmit;$('posExitForm').onsubmit=async e=>{if(!window.posKioskCanLeave()){e.preventDefault();$('posExitError').textContent=exitReason();return;}return originalExitSubmit(e);};
 document.body.classList.add('checkoutRedesign');
 const payLater=document.createElement('button');payLater.id='checkoutPayLater';payLater.textContent='Pay later';payLater.onclick=flowHoldCurrent;$('posPayNow').after(payLater);
 $('posPayNow').onclick=checkoutPayment;$('posFindCart').textContent='Find';$('posFindCart').onclick=checkoutFind;
 $('flowAdjust').textContent='Discounts/ Surcharges';$('flowAdjust').onclick=checkoutAdjustments;$('posDiscard').onclick=checkoutCancelSale;
 for(const id of ['posSalesShortcut','navSales']){const b=$(id);if(b){b.textContent='Print receipts';b.onclick=checkoutReceipts;}}
 const thrift=$('thriftTools');if(thrift)thrift.onclick=async()=>{try{await thriftDesk();}catch(e){posMessage('Thrift store tools could not open: '+e.message);}};
 const renderBeforeCheckout=posRender;posRender=function(){renderBeforeCheckout();if(posCurrent?.lines.length){const totals=$('posCart').querySelector(':scope>p:last-child');if(totals)totals.outerHTML=checkoutTotals(posCurrent);const locked=!!posCurrent.payments?.length;for(const b of $('posCart').querySelectorAll('[data-pos-remove],input,button'))b.disabled=locked||b.disabled;if(locked){const note=document.createElement('p');note.className='checkoutPaymentNotice';note.textContent='Partly paid · Finish payment before changing items or discounts.';$('posCart').append(note);}}payLater.disabled=posBusy||!posCurrent?.lines.length||posCurrent.held;};

}
