'use strict';
const el=id=>document.getElementById(id),money=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(n/100);
const token=location.hash.slice(1);
let busy=false,entryId=null,submitting=false,roundupPrompt=null,roundupSending=false;
function showRoundup(prompt){
 roundupPrompt=prompt;const overlay=el('customerRoundup');overlay.hidden=!prompt;
 if(!prompt)return;
 for(const name of ['surface','text','muted','accent','on-accent','border']){
  overlay.style.removeProperty('--roundup-'+name);
  const value=prompt.theme?.[name];if(value&&CSS.supports('color',value))overlay.style.setProperty('--roundup-'+name,value);
 }
 el('customerRoundupAmount').textContent='+'+money(prompt.amount);
 el('customerRoundupTotal').textContent=money(prompt.total);
 const chosen=typeof prompt.choice==='boolean';for(const id of ['customerRoundupYes','customerRoundupNo'])el(id).disabled=chosen||roundupSending;el('customerRoundupStatus').textContent=chosen?(prompt.choice?'Yes, round up selected.':'No selected.')+' Sending your choice to the cashier…':'';
}
const form=el('customerEntryForm');
form.onsubmit=async e=>{e.preventDefault();if(submitting)return;submitting=true;form.querySelector('button').disabled=true;try{const response=await fetch('/api/customer-entry',{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json','X-Display-Token':token,'X-Dispatch':'1'},body:JSON.stringify({id:entryId,...Object.fromEntries(new FormData(form)),marketing:form.elements.marketing.checked})});const result=await response.json();if(!response.ok)throw Error(result.error||'Could not send your details.');form.reset();form.hidden=true;el('customerEntryDone').hidden=false;}catch(error){el('customerEntryError').textContent=error.message;}finally{submitting=false;form.querySelector('button').disabled=false;}};
function clear(message,note){showRoundup(null);el('completed').hidden=true;el('sale').hidden=true;el('lines').replaceChildren();el('welcome').hidden=false;el('welcomeText').textContent=message;el('welcomeNote').textContent=note;}
async function refresh(){if(busy)return;busy=true;try{const response=await fetch('/api/customer-display',{headers:{'X-Display-Token':token},credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(5000)});const data=await response.json();if(!response.ok)throw Error(data.error||'Display unavailable');el('status').textContent='Connected to checkout';el('storeTitle').textContent=data.store||'CoastYouth Retail';document.title=(data.store||'CoastYouth Retail')+' · Customer display';el('storeLogo').hidden=!data.logo;if(data.logo)el('storeLogo').src=data.logo;el('displayTraining').hidden=!data.training;showRoundup(data.state==='sale'&&!data.entry?data.roundup:null);
el('customerEntry').hidden=!data.entry;if(data.entry){if(entryId!==data.entry.id){entryId=data.entry.id;form.reset();el('customerEntryError').textContent='';}el('sale').hidden=true;el('welcome').hidden=true;form.hidden=data.entry.status==='submitted';el('customerEntryDone').hidden=!form.hidden;return;}if(entryId){entryId=null;form.reset();}
if(!['sale','paid'].includes(data.state)){clear(data.welcome,'Your items will appear here.');return;}
const paid=data.state==='paid';el('completed').hidden=!paid;el('completedThanks').textContent=data.thanks||'Thank you!';el('completedChange').textContent=money(data.change||0);
el('welcome').hidden=true;el('sale').hidden=false;el('store').textContent=data.store;el('donationPrompt').hidden=!data.donation_prompt||paid;el('donationPrompt').textContent=data.donation_prompt||'';
el('lines').replaceChildren(...(data.lines||[]).map(line=>{const row=document.createElement('div');for(const text of [line.weight_milli?(line.weight_milli/1000).toFixed(3)+' lb':line.quantity+' ×',line.name+(line.weight_milli?' · '+money(line.price_per_lb)+'/lb':''),money(line.subtotal)]){const span=document.createElement('span');span.textContent=text;row.append(span);}if(line.discount){const note=document.createElement('small');note.className='displayDiscount';note.textContent=(line.discounts||[]).map(d=>d.label+': saved '+money(d.amount)).join(' · ')||'Saved '+money(line.discount);row.children[1].append(note);}return row;}));
for(const name of ['subtotal','tax','total'])el(name).textContent=money(data[name]);
el('discountRow').hidden=!data.discount;el('discountTotal').textContent='−'+money(data.discount||0);el('surchargeRow').hidden=!data.surcharge;el('surchargeTotal').textContent=money(data.surcharge||0);
el('roundingRow').hidden=data.payment_method==='credit'||paid&&!data.cash_rounding;el('cashRounding').textContent=(data.cash_rounding>0?'+':'')+money(data.cash_rounding||0);
el('appliedPayments').replaceChildren(...(data.payments||[]).map(p=>{const row=document.createElement('div');row.className='row';const name=document.createElement('span'),amount=document.createElement('strong');name.textContent=(p.method==='cash'?'Cash':'Store credit')+' applied';amount.textContent=money(p.amount);row.append(name,amount);return row;}));
el('balanceLabel').textContent=paid?'Balance due':data.payment_method==='credit'?'Balance due · Store credit':'Balance due · Cash';el('balanceDue').textContent=money(paid?0:data.cash_due??data.total);
}catch(e){el('customerEntry').hidden=true;clear('Checkout display unavailable','Please ask your cashier for assistance.');el('status').textContent='Disconnected — reconnecting';}finally{busy=false;}}
el('fullscreen').onclick=()=>document.documentElement.requestFullscreen().catch(()=>{el('status').textContent='Use your browser’s full-screen option.';});
if(token){refresh();setInterval(refresh,2000);}else clear('Pair this display from DESK','Choose Customer display on the cashier’s screen.');

async function answerRoundup(yes){
 if(!roundupPrompt||roundupSending)return;roundupSending=true;showRoundup(roundupPrompt);
 try{const response=await fetch('/api/customer-roundup',{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json','X-Display-Token':token,'X-Dispatch':'1'},body:JSON.stringify({cart:roundupPrompt.cart,revision:roundupPrompt.revision,yes}),signal:AbortSignal.timeout(10000)});const data=await response.json();if(!response.ok)throw Error(data.error||'Please ask your cashier.');roundupPrompt.choice=data.yes;showRoundup(roundupPrompt);}
 catch(e){el('customerRoundupStatus').textContent=e.message;}
 finally{roundupSending=false;for(const id of ['customerRoundupYes','customerRoundupNo'])el(id).disabled=typeof roundupPrompt?.choice==='boolean';}
}
el('customerRoundupYes').onclick=()=>answerRoundup(true);el('customerRoundupNo').onclick=()=>answerRoundup(false);
