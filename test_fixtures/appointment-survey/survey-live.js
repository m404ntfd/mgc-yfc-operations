(()=>{
'use strict';
const apiBase='https://operations.coastyfc.com';
const $=s=>document.querySelector(s),$$=s=>Array.from(document.querySelectorAll(s));
const form=$('#surveyForm'),status=$('#surveyStatus'),retry=$('#surveyRetry');
const token=location.hash.slice(1),labels=['Very poor','Poor','Okay','Good','Excellent'],booking=['Very difficult','Difficult','Okay','Easy','Very easy'];
// Opening another appointment link in the same tab must replace the entire
// form and token, even though fragment-only navigation normally skips reload.
window.addEventListener('hashchange',()=>location.reload());
let busy=false,ready=false;
form.hidden=true;$('.form-intro').hidden=true;
for(const field of $$('[data-rating]')){const name=field.dataset.rating;for(let i=1;i<=5;i++){const label=document.createElement('label'),radio=document.createElement('input'),tile=document.createElement('span'),num=document.createElement('b'),text=document.createElement('span');radio.type='radio';radio.name=name;radio.value=String(i);radio.required=true;radio.setAttribute('aria-label',i+' of 5 — '+(name==='booking'?booking:labels)[i-1]);num.textContent=i;text.textContent=(name==='booking'?booking:labels)[i-1];text.className='rating-caption';tile.append(num,text);label.append(radio,tile);field.querySelector('.rating-options').append(label);}const key=document.createElement('div');key.className='rating-key';key.setAttribute('aria-hidden','true');for(const text of ['1 · '+(name==='booking'?booking:labels)[0],'5 · '+(name==='booking'?booking:labels)[4]]){const span=document.createElement('span');span.textContent=text;key.append(span);}field.querySelector('.rating-options').after(key);}
for(let i=0;i<=10;i++){const label=document.createElement('label'),input=document.createElement('input'),span=document.createElement('span');input.type='radio';input.name='recommend';input.value=String(i);input.required=true;input.setAttribute('aria-label',i+' out of 10');span.textContent=i;label.append(input,span);$('#recommendOptions').append(label);}
async function request(action,body){const response=await fetch(apiBase+'/api/customer-survey/'+action,{method:'POST',credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',headers:{'Content-Type':'application/json'},body:JSON.stringify({token,...body}),signal:AbortSignal.timeout(15000)});const result=await response.json();if(!response.ok)throw Error(result.error||'Unable to contact the survey service. Please try again.');return result;}
function service(type){const word=type==='Delivery'?'delivery':'pickup';$$('[data-service-word]').forEach(s=>s.textContent=word);$('#serviceLabel').textContent='YOUR '+word.toUpperCase()+' EXPERIENCE';$('#heroDescription').textContent='Thank you for supporting Thrift Mart. Tell us about your '+word+' so we can make the next one even better.';}
function success(already=false){ready=false;form.hidden=true;$('.form-intro').hidden=true;$('.hero').hidden=true;status.textContent='';retry.hidden=true;$('#surveyMain').classList.add('survey-complete');$('#success').hidden=false;$('#thanksHeading').textContent=already?'Your feedback has already been received.':'Thank you for sharing.';window.scrollTo({top:0,behavior:'instant'});$('#thanksHeading').focus({preventScroll:true});}
async function load(){if(busy)return;busy=true;retry.hidden=true;status.textContent='Opening your survey…';try{if(!/^[A-Za-z0-9_-]{22}$/.test(token))throw Error('Please use the survey link in your Thrift Mart thank-you text.');const info=await request('info',{});if(info.service!=='coastyouth-customer-survey')throw Error('Unable to open this survey. Please try again.');service(info.type);if(info.submitted){success(true);return;}ready=true;status.textContent='';form.hidden=false;$('.form-intro').hidden=false;}catch(error){status.textContent=error.name==='TimeoutError'?'We could not reach the survey service. Please try again.':error.message;retry.hidden=false;}finally{busy=false;}}
function update(){
 const data=Object.fromEntries(new FormData(form)),follow=data.followup==='yes',contacts=$('#contactFields');
 if(contacts.hidden===follow)contacts.hidden=!follow;
 for(const name of ['name','phone','email']){const input=form.elements[name];if(input.disabled===follow)input.disabled=!follow;if(input.required)input.required=false;}
 const count=String(form.elements.comments.value.length),progress=['overall','booking','arrival','courtesy','care','recommend'].filter(k=>data[k]!==undefined).length+' of 6 answered';
 if($('#commentCount').textContent!==count)$('#commentCount').textContent=count;
 if($('#progress').textContent!==progress)$('#progress').textContent=progress;
}
form.addEventListener('input',update);form.addEventListener('change',update);
form.addEventListener('invalid',()=>{$('#formError').textContent='Please answer the required questions and check any alternate contact information.';},true);
form.onsubmit=async event=>{event.preventDefault();if(busy||!ready||!form.reportValidity())return;busy=true;const button=form.querySelector('[type=submit]');button.disabled=true;$('#formError').textContent='Sending your feedback…';const answers=Object.fromEntries(new FormData(form));try{await request('submit',{answers});success();}catch(error){$('#formError').textContent=(error.name==='TimeoutError'?'Sending could not be confirmed.':error.message)+' Your answers are still here. Please try Send feedback again.';}finally{busy=false;button.disabled=false;}};
retry.onclick=load;update();load();
})();
