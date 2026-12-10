"""In-app exit controls shipped with the native shell, including older servers."""

# These controls use the page's existing theme and closing guards. Shipping them
# with the shell avoids trapping a new full-screen client on an older server.
OPS_EXIT_SCRIPT = r"""
(()=>{
 if(document.getElementById('opsExitDialog'))return;
 const dialog=document.createElement('dialog');dialog.id='opsExitDialog';
 dialog.setAttribute('aria-labelledby','opsExitTitle');
 dialog.innerHTML='<h2 id="opsExitTitle">Exit STORE OPS?</h2><p>Saved records remain on the Operations server.</p><p id="opsExitError" role="alert"></p><div class="actions"><button type="button" id="opsExitConfirm" class="primary">Exit STORE OPS</button><button type="button" id="opsExitCancel">Keep working</button></div>';
 dialog.style.width='min(460px, calc(100vw - 48px))';
 const actions=dialog.querySelector('.actions');actions.style.display='flex';actions.style.flexWrap='wrap';actions.style.gap='12px';
 for(const button of actions.children)button.style.minHeight='48px';
 document.body.append(dialog);
 let busy=false;
 window.showStoreOpsExit=()=>{if(busy)return;document.getElementById('opsExitError').textContent='';if(!dialog.open)dialog.showModal();document.getElementById('opsExitCancel').focus();};
 document.getElementById('opsExitCancel').onclick=()=>{if(!busy)dialog.close();};
 dialog.oncancel=e=>{if(busy)e.preventDefault();};
 document.getElementById('opsExitConfirm').onclick=async()=>{
  if(busy)return;busy=true;for(const button of actions.children)button.disabled=true;
  try{const result=await window.pywebview.api.ops_request_exit();if(result?.error)throw Error(result.error);if(!result?.ok)throw Error('The app could not close. Keep working and try again.');}
  catch(error){document.getElementById('opsExitError').textContent=error.message;}
  finally{busy=false;for(const button of actions.children)button.disabled=false;}
 };
 const button=document.createElement('button');button.type='button';button.id='opsExitButton';button.textContent='Exit STORE OPS';button.style.minHeight='46px';button.style.marginTop='8px';button.onclick=window.showStoreOpsExit;
 (document.querySelector('body>header .connectionInfo')||document.querySelector('body>header')||document.body).append(button);
})();
"""

RECOVERY_EXIT_SCRIPT = r"""
(()=>{
 if(window.desktopRecoveryExitInstalled)return;window.desktopRecoveryExitInstalled=true;
 const ops=typeof window.showStoreOpsExit==='function';
 function sync(){
  for(const container of document.querySelectorAll('#serverConnectionDialog[data-state=failed] .connectionActions,#nativeTerminalSetup,#sectionChooser')){
   if(container.querySelector('[data-desktop-exit]'))continue;
   const button=document.createElement('button');button.type='button';button.dataset.desktopExit='true';button.textContent=ops?'Exit STORE OPS':'Exit POS';button.style.minHeight='46px';button.style.marginTop='8px';
   button.onclick=()=>ops?window.showStoreOpsExit():window.showPosKioskExit?.();container.append(button);
  }
 }
 const observer=new MutationObserver(sync);observer.observe(document.body,{childList:true,subtree:true});sync();
 addEventListener('pagehide',()=>observer.disconnect(),{once:true});
})();
"""
