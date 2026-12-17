// Shared administration belongs to OFFICE; this app updates only this device.
(()=>{
 const office=location.pathname==='/office-ops-settings';
 const moved=new Set([1,2,3,5,7,11,12]);
 const allowed=settingsAllowed;
 settingsAllowed=i=>(office||!moved.has(i))&&allowed(i);
 if(typeof hrOpsButton!=='undefined')hrOpsButton.remove();
 const reports=()=>{$('reportsTab').textContent=document.body.dataset.section==='receipts'?'Receipt Reports':'Dispatch Reports';};
 new MutationObserver(reports).observe(document.body,{attributes:true,attributeFilter:['data-section']});reports();
 $('reports').querySelector('h1').textContent='Dispatch Reports';
 settingsCategory(selectedSettingsCategory);
 if(!office)[...settingsCategories.children].forEach((button,index)=>button.hidden=!settingsGroups[index].panels.some(settingsAllowed));
 if(office){
  document.body.classList.add('officeOpsSettingsEmbed');document.title='CoastYouth Retail OFFICE · Store Ops Settings';
  const panels={'page-colors':11,backups:1,updates:2,'recent-changes':5,jobs:12,vehicles:3,receipts:7};
  const theme=()=>{if(parent===window)return;for(const [local,outer]of [[document.body,parent.document.body],[document.documentElement,parent.document.documentElement]])for(const key of ['theme','retailTheme'])if(outer.dataset[key])local.dataset[key]=outer.dataset[key];const palette=parent.getComputedStyle(parent.document.body);for(const key of ['bg','head','surface','text','muted','border','action','accent'])document.body.style.setProperty('--rt-'+key,palette.getPropertyValue('--rt-'+key));};
  if(parent!==window){const observer=new MutationObserver(theme);for(const el of [parent.document.body,parent.document.documentElement])observer.observe(el,{attributes:true,attributeFilter:['data-theme','data-retail-theme']});addEventListener('pagehide',()=>observer.disconnect(),{once:true});}
  chooseLanding=async()=>{if(!user)return;tab('settings');const index=panels[location.hash.slice(1)];theme();if(index!==undefined&&settingsAllowed(index))settingsSection(index);else{$('settingsEmpty').hidden=false;$('settingsEmpty').textContent='Your role does not have access to this setting.';}};
  addEventListener('hashchange',()=>{if(!hasUnfinishedWork())chooseLanding();});
  return;
 }
 if(location.pathname!=='/'&&!location.pathname.startsWith('/mobile'))return;
 const button=$('serverUpdateButton');button.textContent='Check for App Update';
 const permissions=applyPermissions;applyPermissions=function(...args){const result=permissions(...args);button.hidden=!user;return result;};
 const signedIn=updateSignedInUser;updateSignedInUser=function(...args){const result=signedIn(...args);button.hidden=!user;return result;};
 button.hidden=!user;
 let dialog=null,checking=false,installing=false,frozen=false,offer=null,timer=null,checkedUser=null,scheduled=false;
 const native=()=>window.pywebview?.api;
 const clean=()=>!!user&&!hasUnfinishedWork()&&!window.opsUpdateInstalling;
 window.opsUpdateSessionReady=()=>!!user&&document.body.dataset.section!=='signin';
 window.opsUpdateFreeze=()=>{
  if(!installing||!dialog?.open||!clean())return false;
  frozen=true;window.opsUpdateInstalling=true;document.body.inert=true;dialog.inert=true;
  dialog.querySelector('[role=status]').textContent='Downloading and verifying STORE OPS '+offer.version+'… The application will restart when ready.';return true;
 };
 window.opsUpdateCanRestart=()=>frozen&&!!user&&!!dialog?.open&&!hasUnfinishedWork();
 window.opsUpdateUnfreeze=()=>{frozen=false;window.opsUpdateInstalling=false;document.body.inert=false;if(dialog)dialog.inert=false;};
 function close(){clearTimeout(timer);if(!installing&&dialog){dialog.close();dialog.remove();dialog=null;}}
 function show(message,update=false,automatic=false){
  close();dialog=document.createElement('dialog');dialog.className='opsAppUpdate';dialog.id='opsAppUpdateDialog';dialog.setAttribute('aria-labelledby','opsAppUpdateTitle');
  dialog.innerHTML='<h2 id="opsAppUpdateTitle">STORE OPS app update</h2><p role="status" aria-live="polite"></p><div class="actions"><button type="button" data-ops-update class="primary" hidden>Update and restart</button><button type="button" data-ops-close>Close</button></div>';
  dialog.querySelector('[role=status]').textContent=message;document.body.append(dialog);dialog.showModal();
  const go=dialog.querySelector('[data-ops-update]'),cancel=dialog.querySelector('[data-ops-close]');go.hidden=!update;cancel.textContent=update?'Later':'Close';cancel.onclick=close;
  dialog.oncancel=e=>{e.preventDefault();close();};go.onclick=install;
  if(update&&automatic)timer=setTimeout(install,5000);
 }
 async function install(){
  clearTimeout(timer);if(installing||!offer||!dialog?.open)return;
  if(!clean()){dialog.querySelector('[role=status]').textContent='Save or finish your current work, then select Update and restart. Your work has been kept open.';return;}
  installing=true;
  try{const result=await native().ops_restart_update(offer.version);if(result?.error)throw Error(result.error);if(!result?.ok)throw Error('The update did not start. Try again.');}
  catch(error){window.opsUpdateUnfreeze();dialog.querySelector('[role=status]').textContent='STORE OPS was kept open. '+error.message;}
  finally{if(!frozen)installing=false;}
 }
 async function check(automatic=false){
  if(!user||checking||installing)return;
  if(!native()?.ops_check_update){if(!automatic)show(native()?'Install the latest STORE OPS desktop version to enable checks from this button. Your administrator can provide the installer.':'You are using STORE OPS in a web browser. This page is supplied by the Operations server. Reload to receive installed server changes; ask an administrator to update the server when needed.');return;}
  checking=true;button.disabled=true;const account=user.name;
  try{
   const result=await native().ops_check_update();if(!user||user.name!==account)return;if(result?.error)throw Error(result.error);
   offer=result.available&&!result.blocked?result:null;
   if(result.blocked)show('STORE OPS '+result.version+' requires Operations server '+result.minimum_server+' or newer. This server is '+result.server+'. Ask an administrator to update the server first. You can continue using the current app.');
   else if(offer)show('STORE OPS '+offer.version+' is available. '+(automatic?'This app will update and restart in 5 seconds. Select Later to keep working.':'Select Update and restart to install it on this computer.'),true,automatic);
   else if(!automatic)show('STORE OPS is up to date (version '+result.current+').');
  }catch(error){if(!automatic)show('Unable to check for an app update. '+error.message);else toast('The app update check could not finish. Use Menu → Check for App Update to try again.');}
  finally{checking=false;button.disabled=false;}
 }
 button.onclick=()=>check(false);
 window.resetOpsLoginCheck=()=>{checkedUser=null;if(!installing)close()};
 function loginCheck(){
  if(!user){checkedUser=null;scheduled=false;if(!installing)close();return;}
  if(checkedUser===user.name||scheduled||!native()?.ops_check_update)return;
  if(document.querySelector('dialog[open]')||hasUnfinishedWork())return;
  scheduled=true;checkedUser=user.name;check(true).finally(()=>scheduled=false);
 }
 const bootBefore=boot;boot=async function(...args){await bootBefore(...args);button.hidden=!user;loginCheck();};
 addEventListener('pywebviewready',loginCheck);setInterval(loginCheck,1000);loginCheck();
})();
