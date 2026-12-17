// PIN sign-in uses our keypad, not the phone's software keyboard.
(()=>{

 const inputs=()=>[...document.querySelectorAll('#deskPinForm [name=pin],#opsStaffPin,#quickClockForm [name=pin]')];
 const isTouch=()=>document.documentElement.dataset.mobileView==='mobile'||matchMedia('(pointer:coarse)').matches||matchMedia('(max-width:740px)').matches||/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
 function addPinSetup(input,replace=false){
  const start=document.createElement('button');
  start.type='button';start.className='staffPinLegacy';start.textContent=replace?'Change six-digit PIN':'No PIN? Text me a temporary PIN';
  if(replace)input.closest("label").after(start);else input.form.append(start);
  start.onclick=()=>{
   const dialog=document.createElement('dialog');
   dialog.setAttribute('aria-label','Set up a staff PIN');
   dialog.style.cssText='width:min(410px,94vw);max-height:94dvh;overflow:auto;box-sizing:border-box';
   dialog.innerHTML=`<form style="display:grid;gap:12px" autocomplete="off">
    <h2>Set up a staff PIN</h2>
    <p role="status">For employees without a PIN. Enter your username and the mobile number saved in OFFICE.</p>
    <div data-fields style="display:grid;gap:10px">
     <label>Username<input name="username" required maxlength="80" autocomplete="off"></label>
     <label>Mobile number<input name="phone" type="tel" required maxlength="30" autocomplete="off"></label>
    </div>
    <p role="alert" hidden></p>
    <button class="primary" type="submit">Text me a temporary PIN</button>
    <button type="button" data-close>Cancel</button></form>`;
   document.body.append(dialog);
   const form=dialog.querySelector('form'),fields=form.querySelector('[data-fields]'),submit=form.querySelector('[type=submit]'),notice=form.querySelector('[role=status]'),error=form.querySelector('[role=alert]');
   function pinFields(spec){
      fields.innerHTML=spec.map(([label,name,size])=>`<label>${label}<input name="${name}" type="password" inputmode="numeric" autocomplete="off" pattern="[0-9]{${size}}" maxlength="${size}" required></label>`).join('');
      if(isTouch()){
       const pad=document.createElement('div');pad.className='staffPinKeys';fields.append(pad);
       const inputs=[...fields.querySelectorAll('input')];let current=inputs[0];
       for(const el of inputs){el.readOnly=true;el.inputMode='none';el.onfocus=()=>current=el;}
       for(const key of ['1','2','3','4','5','6','7','8','9','Clear','0','⌫']){
        const button=document.createElement('button');button.type='button';button.textContent=key;
        button.onclick=()=>{current.value=key==='Clear'?'':key==='⌫'?current.value.slice(0,-1):(current.value+key).slice(0,current.maxLength);
         if(current.value.length===current.maxLength)current=inputs[inputs.indexOf(current)+1]||current;current.focus();
         if(current.name==='oldPin'&&current.value.length===6)form.requestSubmit();};
        pad.append(button);
       }
      }
      fields.querySelector('input').focus();
   }
   if(replace){
    input.value='';
    dialog.setAttribute('aria-label','Change six-digit PIN');
    form.querySelector('h2').textContent='Change six-digit PIN';
    notice.textContent='A four-digit PIN is now required. Verify your old PIN to choose a four-digit PIN for Time Clock, DESK and STORE OPS.';
    submit.textContent='Verify PIN';
    pinFields([['Current six-digit PIN','oldPin',6]]);
    fields.addEventListener('input',e=>{if(e.target.name==='oldPin'&&e.target.value.length===6)form.requestSubmit();});
   }
   let challenge='',busy=false;
   dialog.onclose=()=>{form.reset();dialog.remove();};
   dialog.querySelector('[data-close]').onclick=()=>dialog.close();
   dialog.oncancel=e=>{if(busy)e.preventDefault();};
   form.onsubmit=async e=>{
    e.preventDefault();if(busy)return;
    error.hidden=true;
    const values=Object.fromEntries(new FormData(form));
    if(replace&&!challenge&&!/^[0-9]{6}$/.test(values.oldPin)){error.textContent='Enter your old six-digit PIN.';error.hidden=false;return;}
    if(challenge&&((!replace&&!/^[0-9]{6}$/.test(values.code))||!/^[0-9]{4}$/.test(values.newPin))){error.textContent=replace?'Choose four digits.':'Enter the six-digit code and a new four-digit PIN.';error.hidden=false;return;}
    if(challenge&&values.newPin!==values.repeatPin){error.textContent='The new PINs must match.';error.hidden=false;return;}
    busy=true;submit.disabled=true;dialog.querySelector('[data-close]').disabled=true;
    try{
     if(!challenge){
      const reply=await api('staff-pin-setup',replace?{action:'verify_old',pin:values.oldPin}:{action:'request',...values});
      challenge=reply.challenge;
      notice.textContent=replace?'Choose a new four-digit PIN and enter it twice within three minutes.':'If your details match an eligible profile, a six-digit temporary PIN will arrive by text. It expires in 10 minutes. If no text arrives, ask a manager to check your profile.';
      const spec=[['New four-digit PIN','newPin',4],['Confirm new PIN','repeatPin',4]];
      if(!replace)spec.unshift(['Temporary PIN','code',6]);
      pinFields(spec);
      submit.textContent='Save PIN and sign in';
     }else{
      await api('staff-pin-setup',{action:replace?'replace_old':'set',challenge,code:values.code,pin:values.newPin});
      dialog.close();input.value=values.newPin;
      input.dispatchEvent(new Event('input',{bubbles:true}));
     }
    }catch(err){if(replace&&!challenge){form.reset();form.elements.oldPin.focus();}error.textContent=err.message;error.hidden=false;}
    finally{busy=false;submit.disabled=false;dialog.querySelector('[data-close]').disabled=false;}
   };
   dialog.showModal();
  };
 }
 function configure(input){
  if(input.dataset.pinDigits)return;
  input.dataset.pinDigits='4';
  input.minLength=input.maxLength=4;
  input.pattern='[0-9]{4}';
  addPinSetup(input,true);
  addPinSetup(input);
 }
 function sync(){for(const input of inputs()){configure(input);input.inputMode='none';input.readOnly=isTouch();input.setAttribute('virtualkeyboardpolicy','manual');}}
 const length=input=>Number(input.dataset.pinDigits||4);
 window.PinKeypad={isTouch,sync,length,reset(input){configure(input);input.value='';}};
 document.addEventListener('input',event=>{
  const input=event.target;if(!inputs().includes(input)||input.disabled)return;sync();
  input.value=input.value.replace(/[^0-9]/g,'').slice(0,length(input));
  if(input.value.length===length(input))input.form.requestSubmit(input.form.querySelector('button[type=submit],button.primary:not([type])'));
 });
 const quick=document.querySelector('#quickClockForm [name=pin]');
 if(quick){
  const keys=document.createElement('div');keys.className='staffPinKeys';keys.setAttribute('aria-label','Time Clock PIN keypad');quick.closest('label').after(keys);
  for(const key of ['1','2','3','4','5','6','7','8','9','Clear','0','⌫']){
   const button=document.createElement('button');button.type='button';button.textContent=key;if(key==='⌫')button.setAttribute('aria-label','Delete last digit');
   button.onclick=()=>{quick.value=key==='Clear'?'':key==='⌫'?quick.value.slice(0,-1):(quick.value+key).slice(0,length(quick));quick.dispatchEvent(new Event('input',{bubbles:true}));};keys.append(button);
  }
 }
 document.addEventListener('focusin',event=>{if(inputs().includes(event.target))sync();});
 document.addEventListener('keydown',event=>{
  const input=event.target;if(!inputs().includes(input)||!input.readOnly||event.ctrlKey||event.altKey||event.metaKey||event.isComposing)return;
  if(!/^[0-9]$/.test(event.key)&&!['Backspace','Enter'].includes(event.key))return;
  event.preventDefault();if(event.key==='Enter'){if(!event.repeat)input.form.requestSubmit(input.form.querySelector('button[type=submit],button.primary:not([type])'));return;}
  if(input.disabled)return;input.value=event.key==='Backspace'?input.value.slice(0,-1):(input.value+event.key).slice(0,length(input));input.dispatchEvent(new Event('input',{bubbles:true}));
 });
 new MutationObserver(sync).observe(document.documentElement,{attributes:true,attributeFilter:['data-mobile-view']});
 window.addEventListener('resize',sync);sync();queueMicrotask(sync);
})();
