// PIN sign-in uses our keypad, not the phone's software keyboard.
(()=>{
 const modes=new WeakMap();
 const inputs=()=>[...document.querySelectorAll('#deskPinForm [name=pin],#opsStaffPin,#quickClockForm [name=pin]')];
 const isTouch=()=>document.documentElement.dataset.mobileView==='mobile'||matchMedia('(pointer:coarse)').matches||matchMedia('(max-width:740px)').matches||/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
 function configure(input){
  if(input.dataset.pinDigits)return;
  const toggle=document.createElement('button');toggle.type='button';toggle.className='staffPinLegacy';
  function mode(digits){
   input.minLength=0;input.maxLength=digits;input.minLength=digits;input.pattern='[0-9]{'+digits+'}';input.value='';input.dataset.pinDigits=String(digits);
   toggle.textContent=digits===4?'Use existing six-digit PIN':'Use four-digit PIN';toggle.setAttribute('aria-pressed',String(digits===6));
   if(input.id==='opsStaffPin')document.querySelector('#opsPinHelp').textContent='Enter your '+digits+'-digit staff PIN. Sign-in starts automatically.';
  }
  toggle.onclick=()=>{mode(input.dataset.pinDigits==='4'?6:4);input.focus();};input.closest('label').after(toggle);modes.set(input,mode);mode(4);
 }
 function sync(){for(const input of inputs()){configure(input);input.inputMode='none';input.readOnly=isTouch();input.setAttribute('virtualkeyboardpolicy','manual');}}
 const length=input=>Number(input.dataset.pinDigits||4);
 window.PinKeypad={isTouch,sync,length,reset(input){configure(input);modes.get(input)?.(4);}};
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
