// STORE OPS sign-in and navigation. OFFICE's shared workspaces retain their own navigation.
(()=>{
 if(!['/','/mobile','/mobile/'].includes(location.pathname))return;
 const passwordForm=$('login'),auth=$('auth');
 const pinForm=document.createElement('form');pinForm.id='opsPinLogin';pinForm.autocomplete='off';
 pinForm.innerHTML='<h2>Welcome back</h2><label for="opsStaffPin">Staff PIN<input id="opsStaffPin" name="pin" type="password" inputmode="none" readonly pattern="[0-9]{4}" maxlength="4" required autocomplete="off" aria-describedby="opsPinHelp"></label><p id="opsPinHelp">Enter your 4-digit staff PIN.</p><div class="opsPinKeys" aria-label="PIN keypad"></div><button type="submit" class="primary">Sign in</button><p id="opsPinError" role="alert"></p>';
 const switcher=document.createElement('button');switcher.id='opsLoginSwitch';switcher.type='button';
 passwordForm.before(pinForm,switcher);
 // Keep quick Time Clock available with either sign-in method.
 if($('loginTimeClock'))switcher.after($('loginTimeClock'));
 let method='pin',submitting=false;
 function loginMode(focus=false){
  const pin=!setup&&method==='pin';pinForm.hidden=!pin;passwordForm.hidden=pin;switcher.hidden=!!setup;
  switcher.textContent=pin?'Use username and password':'Use staff PIN';switcher.setAttribute('aria-expanded',String(!pin));
  window.PinKeypad?.sync();
  if(focus&&!auth.hidden)(pin?pinForm.elements.pin:passwordForm.elements.name).focus();
 }
 window.opsLoginMode=loginMode;
 switcher.onclick=()=>{if(submitting)return;method=method==='pin'?'password':'pin';pinForm.reset();passwordForm.reset();$('authError').textContent=$('opsPinError').textContent='';loginMode(true);};
 for(const key of ['1','2','3','4','5','6','7','8','9','Clear','0','⌫']){
  const button=document.createElement('button');button.type='button';button.textContent=key;if(key==='⌫')button.setAttribute('aria-label','Delete last digit');
  button.onclick=()=>{const field=pinForm.elements.pin;if(key==='Clear')field.value='';else if(key==='⌫')field.value=field.value.slice(0,-1);else if(field.value.length<(window.PinKeypad?.length(field)||4))field.value+=key;field.dispatchEvent(new Event('input',{bubbles:true}));field.focus();};pinForm.querySelector('.opsPinKeys').append(button);
 }
 pinForm.onsubmit=async event=>{
  event.preventDefault();if(submitting)return;if(!/^[0-9]{4}$/.test(pinForm.elements.pin.value)){$('opsPinError').textContent='Enter your 4-digit staff PIN.';return;}submitting=true;$('opsPinError').textContent='';
  const pin=pinForm.elements.pin.value;for(const control of pinForm.elements)control.disabled=true;switcher.disabled=true;
  try{await api('ops-pin-login',{pin});pinForm.reset();await boot();}
  catch(error){pinForm.reset();$('opsPinError').textContent=error.message;}
  finally{submitting=false;for(const control of pinForm.elements)control.disabled=false;switcher.disabled=false;if(!auth.hidden)pinForm.elements.pin.focus();}
 };
 const footer=document.createElement('footer');footer.id='opsSignOutFooter';footer.hidden=true;
 footer.innerHTML='<span data-ops-signed-in></span><button type="button" id="opsBottomSignOut">Sign out</button><p role="status" data-ops-signout-status></p>';
 document.body.append(footer);
 let signingOut=false;
 async function signOut(){
  if(signingOut||!user)return;
  const status=footer.querySelector('[data-ops-signout-status]');
  if(writesInFlight||shiftAutoBusy||receiptBusy||workBusy||workMoveBusy){status.textContent='Please wait for the current save or upload to finish before signing out.';toast(status.textContent);return;}
  if(hasUnfinishedWork()&&!confirm('Sign out and discard your unsaved changes? Saved records will be kept.'))return;
  signingOut=true;$('opsBottomSignOut').disabled=true;clearTimeout(shiftAutoTimer);
  try{await api('logout',{pushDevice:commPushId()});changedForms.clear();shiftAutoDirty=false;shiftAutoAttempt=null;clearInterval(timer);location.replace(location.pathname+location.search);}
  catch(error){status.textContent=error.message;toast(error.message);signingOut=false;$('opsBottomSignOut').disabled=false;}
 }
 $('opsBottomSignOut').onclick=$('logout').onclick=signOut;
 let options=null,nested=false;
 function available(section){
  if(!user)return false;
  if(options)return options.options.some(o=>o.id===section);
  if(section==='dispatch'&&!can('view_schedule'))return false;
  if(section==='paging'&&!can('send_pages')&&!can('receive_pages'))return false;
  return !!user.admin||(user.ops_pages||['dispatch','paging','receipts','print','workforce','comms','settings']).includes(section);
 }
 function allow(section){if(!user)return requireSignIn();if(nested||available(section))return true;toast('Your role does not have access to this page. Ask an administrator to update your access in OFFICE.');return false;}
 window.opsPageAllowed=allow;
 window.opsAvailablePages=()=>options?.options||[['dispatch','Dispatch'],['workforce','Time & Schedule'],['comms','Communications'],['receipts','Receipts & Accounting'],['print','Dashboard'],['paging','Paging'],['settings','Settings']].filter(([id])=>available(id)).map(([id,label])=>({id,label}));
 function inside(task){const previous=nested;nested=true;$('opsNoPages')?.setAttribute('hidden','');try{return task();}finally{nested=previous;}}
 const priorSection=storeSection;
 storeSection=function(section){section=section===true?'paging':section===false?'dispatch':section;if(!allow(section))return;if(section==='comms')return commOpen();if(section==='settings')return inside(()=>{priorSection('dispatch');tab('settings');});return inside(()=>priorSection(section));};
 const priorWork=workOpen;workOpen=function(quick=false,...args){if(!quick&&!allow('workforce'))return;return inside(()=>priorWork(quick,...args));};
 const priorComms=commOpen;commOpen=function(...args){if(!allow('comms'))return;return inside(()=>priorComms(...args));};
 const priorTab=tab;tab=function(name,...args){if(name==='settings'&&!allow('settings'))return;return priorTab(name,...args);};
 // Settings has its own access check; it must not depend on access to Dispatch.
 $('appearanceMenu').onclick=()=>storeSection('settings');
 function navigation(){
  for(const id of ['dispatch','paging','receipts','print','printorders','workforce','comms'])$(id+'Section').hidden=!available(id);
  if(!available('dispatch')||!can('see_requests'))pendingTab('dispatch',false);
  if(!available('printorders'))pendingTab('printorders',false);
  $('appearanceMenu').hidden=$('settingsTab').hidden=!available('settings');
  $('chooseStartSection').hidden=!user||options?.allow_choice===false||!options?.options.length;
  footer.hidden=!user||!auth.hidden;footer.querySelector('[data-ops-signed-in]').textContent=user?'Signed in as '+user.name:'';
  window.syncOpsMobileDock?.();
 }
 const beforePermissions=applyPermissions;applyPermissions=function(...args){const result=beforePermissions(...args);navigation();return result;};
 const beforeSignedIn=updateSignedInUser;updateSignedInUser=function(...args){const result=beforeSignedIn(...args);navigation();return result;};
 const noPages=document.createElement('section');noPages.id='opsNoPages';noPages.className='panel';noPages.hidden=true;noPages.innerHTML='<h2>No STORE OPS pages are assigned</h2><p>Ask an administrator to enable pages for your role in OFFICE. You can sign out below.</p>';$('app').after(noPages);
 setInterval(checkPrintTab,10000);
 function acceptPreference(preference){options=preference;populateDailySections(preference);navigation();checkPrintTab();}
 window.opsRefreshPageAccess=preference=>{
  if(!user)return;options=preference;navigation();
  const current=document.body.dataset.section;
  if(current!=='signin'&&((current==='none'&&preference.options.length)||(current!=='none'&&!available(current)))&&!hasUnfinishedWork()&&!document.querySelector('dialog[open]'))chooseLanding().catch(error=>toast(error.message));
 };
 window.opsChooseLanding=async function(force=false){
  const preference=await api('account/landing');acceptPreference(preference);noPages.hidden=true;
  if(!preference.options.length){for(const id of ['app','paging','receipts','printPurpose','workforce','communications','receiptHistory','settings'])if($(id))$(id).hidden=true;commPanel.hidden=true;$('sectionChooser').close();noPages.hidden=false;setSectionHeader('No pages assigned','none');return;}
  const receipt=requestedReceipts&&preference.options.some(o=>o.id==='receipts');requestedReceipts=false;
  if(preference.section&&(!force||!preference.allow_choice)){$('sectionChooser').close();storeSection(receipt?'receipts':preference.section);return;}
  setSectionHeader('Choose your starting page','signin');if(!$('sectionChooser').open)$('sectionChooser').showModal();
 };
 // A user with no saved starting page can still sign out from the chooser.
 const chooserExit=document.createElement('button');chooserExit.type='button';chooserExit.textContent='Sign out';chooserExit.onclick=signOut;$('sectionChooser').append(chooserExit);
 const priorBoot=boot;boot=async function(...args){const wasSignedIn=!!user;if(!wasSignedIn)method='pin';await priorBoot(...args);if(!user){if(wasSignedIn)method='pin';options=null;noPages.hidden=true;}loginMode(!user);navigation();};
 new MutationObserver(()=>{loginMode();navigation();}).observe(auth,{attributes:true,attributeFilter:['hidden']});
 loginMode();navigation();
})();
