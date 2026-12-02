// Shared Operations settings, rendered directly in OFFICE with its current theme.
let officeOpsSettingsView=null;
async function officeDispatchPresetEditor(root,alive,editor,actions){
 const data=await api('dispatch-notifications/presets');if(!alive())return;
 let presets=data.presets,selected='',editing=null,deleting=false;
 const section=document.createElement('section');section.id='officeDispatchPresets';
 section.innerHTML=`<div class="opsFormBody"><h3>Driver message presets</h3><p>Add reusable messages for the reservation’s <strong>Text customer…</strong> button. Drivers can also choose <strong>Custom message</strong> to write their own. These messages are sent manually.</p><div class="dispatchPresetList" aria-label="Saved message presets"></div><div class="opsButtons"><button type="button" data-preset-new>New preset</button><button type="button" data-preset-edit>✎ Edit</button><button type="button" data-preset-copy>×2 Copy</button><button type="button" data-preset-delete>🗑 Delete</button></div><p role="status" data-preset-status></p></div><form id="officeDispatchPresetForm">${actions.replace('Save changes','Add preset')}<div class="opsFormBody"><h4 data-preset-heading>Add a preset</h4><label for="dispatchPresetName">Preset name<input id="dispatchPresetName" name="preset_name" maxlength="80" required placeholder="For example: Arrival delayed"></label><label for="dispatchPresetMessage">Message<textarea id="dispatchPresetMessage" name="preset_message" rows="4" maxlength="1000" required placeholder="Hi {customer}, our team is running a little behind for your {type}. We’ll keep you updated."></textarea></label><p class="opsHint">Use {customer} for the customer’s name and {type} for pickup or delivery. Up to 1,000 characters.</p><strong>Sample preview</strong><p class="dispatchMessagePreview" data-preset-preview></p></div></form>`;
 root.querySelector('.opsSettingsMain').append(section);
 const form=section.querySelector('form'),status=section.querySelector('[data-preset-status]'),name=form.elements.preset_name,message=form.elements.preset_message;
 function preview(){section.querySelector('[data-preset-preview]').textContent=message.value.replaceAll('{customer}','Jordan').replaceAll('{type}','pickup');}
 form.addEventListener('input',preview);
 function render(){
  section.querySelector('.dispatchPresetList').innerHTML=presets.length?presets.map(p=>`<button type="button" data-preset="${esc(p.id)}" aria-pressed="${p.id===selected}"><strong>${esc(p.name)}</strong><span>${esc(p.message)}</span></button>`).join(''):'<p>No presets yet. Add your first message below.</p>';
  for(const action of ['edit','copy','delete'])section.querySelector('[data-preset-'+action+']').disabled=!selected||deleting;
  for(const button of section.querySelectorAll('[data-preset]'))button.onclick=()=>{if(!clean())return;selected=button.dataset.preset;render();};
 }
 const edit=editor(form,async()=>{
  if(deleting)throw Error('Wait for the deletion to finish.');
  const result=await api('dispatch-notifications/presets',{action:editing?'edit':'add',...(editing?{id:editing.id,revision:editing.revision}:{}),name:name.value,message:message.value});
  if(!alive())return;presets=result.presets;selected=editing?.id||presets.find(p=>p.name===name.value.trim())?.id||'';editing=null;name.value='';message.value='';section.querySelector('[data-preset-heading]').textContent='Add a preset';form.querySelector('[data-ops-save]').textContent='Add preset';preview();render();
 },'Message preset saved.');
 function clean(){if(deleting||edit.isBusy())return false;if(changedForms.has(form)){status.textContent='Save or discard your preset changes first.';return false;}status.textContent='';return true;}
 function reset(preset=null){editing=preset;name.value=preset?.name||'';message.value=preset?.message||'';section.querySelector('[data-preset-heading]').textContent=preset?'Edit preset':'Add a preset';form.querySelector('[data-ops-save]').textContent=preset?'Save preset':'Add preset';preview();edit.reset();}
 section.querySelector('[data-preset-new]').onclick=()=>{if(clean()){selected='';reset();render();name.focus();}};
 section.querySelector('[data-preset-edit]').onclick=()=>{if(clean()){reset(presets.find(p=>p.id===selected));name.focus();}};
 section.querySelector('[data-preset-copy]').onclick=()=>{if(!clean())return;const p=presets.find(p=>p.id===selected);if(!p)return;reset();name.value=p.name.slice(0,73)+' (copy)';message.value=p.message;preview();edit.mark();name.focus();};
 section.querySelector('[data-preset-delete]').onclick=async()=>{
  if(!clean())return;const p=presets.find(p=>p.id===selected);if(!p||!confirm('Delete “'+p.name+'” from the message choices? Previously sent messages will stay in history.'))return;
  deleting=true;render();const controls=[...form.querySelectorAll('input,textarea,button')].map(e=>[e,e.disabled]);controls.forEach(([e])=>e.disabled=true);
  try{const result=await api('dispatch-notifications/presets',{action:'delete',id:p.id,revision:p.revision});if(!alive())return;presets=result.presets;selected='';controls.forEach(([e,disabled])=>e.disabled=disabled);reset();status.textContent='Preset deleted. Sent message history was kept.';}
  catch(error){if(alive()){controls.forEach(([e,disabled])=>e.disabled=disabled);status.textContent=error.message;}}
  finally{deleting=false;if(alive())render();}
 };
 render();preview();
}
function officeOpsSettingsClose(){
 const view=officeOpsSettingsView;if(!view)return;
 officeOpsSettingsView=null;clearInterval(view.timer);
 for(const form of view.root.querySelectorAll('form'))changedForms.delete(form);
 view.root.remove();
}
async function officeOpsSettingsOpen(card){
 posMessage('');
 const root=document.createElement('section');root.id='officeOpsSettings';
 root.innerHTML=`<div class="opsScope">GLOBAL SETTINGS <span>Applies across all stores</span></div><p class="opsIntro">${esc(card.description)}</p><div class="opsSettingsContent" aria-busy="true"><p role="status">Loading settings…</p></div>`;
 $('officeWork').append(root);
 const view={root,card,timer:null};officeOpsSettingsView=view;
 const alive=()=>officeOpsSettingsView===view&&!!user&&$('auth').hidden;
 const content=root.querySelector('.opsSettingsContent');
 const show=(body,help)=>{content.innerHTML=`<div class="opsSettingsGrid"><div class="opsSettingsMain">${body}</div><aside class="opsSettingsHelp">${help}</aside></div>`;};
 const note=(title,text)=>`<h3>${esc(title)}</h3><p>${esc(text)}</p>`;
 const actions='<div class="opsSaveBar"><button type="submit" class="primary" data-ops-save>Save changes</button><button type="button" data-ops-discard>Discard changes</button><p data-ops-status role="status" aria-live="polite">No unsaved changes.</p></div>';
 function editor(form,save,message){
  const status=form.querySelector('[data-ops-status]'),saveButton=form.querySelector('[data-ops-save]'),discard=form.querySelector('[data-ops-discard]');
  let baseline,values,busy=false;
  function capture(){values=[...form.elements].filter(e=>e.name).map(e=>[e,e.value,e.checked]);baseline=snapshot(form);for(const [e,v]of values)if(e.tagName==='TEXTAREA')e.defaultValue=v;}
  function mark(){if(busy)return;const dirty=snapshot(form)!==baseline;if(dirty)changedForms.set(form,snapshot(form));else changedForms.delete(form);status.textContent=dirty?'Unsaved changes. Save or discard before leaving.':'No unsaved changes.';saveButton.disabled=discard.disabled=!dirty;}
  capture();mark();form.addEventListener('input',mark);form.addEventListener('change',mark);
  discard.onclick=()=>{if(busy)return;for(const [e,v,checked]of values){e.value=v;e.checked=checked;}form.dispatchEvent(new Event('input',{bubbles:true}));changedForms.delete(form);status.textContent='Changes discarded.';posMessage('Changes discarded.');};
  form.onsubmit=async event=>{
   event.preventDefault();if(busy||!form.reportValidity())return;
   busy=true;const controls=[...form.querySelectorAll('input,select,textarea,button')].map(e=>[e,e.disabled]);controls.forEach(([e])=>e.disabled=true);status.textContent='Saving changes…';
   try{await save();if(!alive())return;controls.forEach(([e,disabled])=>e.disabled=disabled);capture();changedForms.delete(form);saveButton.disabled=discard.disabled=true;status.textContent=message;posMessage(message);}
   catch(error){if(alive()){controls.forEach(([e,disabled])=>e.disabled=disabled);changedForms.set(form,snapshot(form));saveButton.disabled=discard.disabled=false;status.textContent='Not saved. '+error.message;}}
   finally{busy=false;}
  };
  return {mark,isBusy:()=>busy,reset(){capture();changedForms.delete(form);mark();}};
 }
 try{
  switch(card.action){
   case 'ops-notifications':{
    const data=await api('dispatch-notifications/settings');if(!alive())return;
    let settings=data.settings;
    show(`<form id="officeDispatchMessages">${actions}<div class="opsFormBody"><h3>Pickup & delivery texts</h3><div class="opsIncluded"><strong>Mobiz · sms.coastyfc.com</strong><span>${esc(data.service_message)}</span></div>${[['on_way','On our way','Once per reservation when a staff member selects In Route / In Progress. Changing the status back will not send it again.'],['completed','Thank you','Once per reservation when a staff member selects Completed. Changing the status back will not send it again.']].map(([key,title,help])=>`<fieldset class="dispatchMessageEditor"><legend>${title}</legend><label class="dispatchMessageToggle"><input type="checkbox" name="${key}_enabled" ${settings[key+'_enabled']?'checked':''} ${data.service_ready||settings[key+'_enabled']?'':'disabled'}> Send automatically</label><p class="opsHint">${help}</p><label for="dispatch_${key}">Message</label><textarea id="dispatch_${key}" name="${key}_message" rows="4" maxlength="1000" required>${esc(settings[key+'_message'])}</textarea><p class="opsHint">Use {customer} for the customer’s name and {type} for pickup or delivery.</p><strong>Sample preview</strong><p class="dispatchMessagePreview" data-preview="${key}"></p></fieldset>`).join('')}</div></form>`,note('Messages follow the appointment','These settings apply to dispatch across all stores. Saving settings does not text past appointments. Each automatic message is sent once for that appointment’s milestone.')+note('Before sending again','Text On Our Way and Text Thank You warn staff when that message has already been sent or sending is uncertain. Staff choose whether to resend. A message still waiting to send cannot be duplicated.')+note('Phone calls','Recorded calls are planned for a later step. The Call button continues to open a normal call so staff can speak or leave voicemail.')+note('Connect Mobiz','An administrator connects the account using the secure fields on this page. Review the messages and arrange a test before enabling automatic texts. Credential verification does not send a text or confirm delivery.'));
    const form=root.querySelector('#officeDispatchMessages');
    const preview=()=>{for(const key of ['on_way','completed'])root.querySelector(`[data-preview=${key}]`).textContent=form.elements[key+'_message'].value.replaceAll('{customer}','Jordan').replaceAll('{type}','pickup');};
    form.addEventListener('input',preview);preview();
    const messageEditor=editor(form,async()=>{const payload={revision:settings.revision};for(const key of ['on_way','completed']){payload[key+'_enabled']=form.elements[key+'_enabled'].checked;payload[key+'_message']=form.elements[key+'_message'].value;}const result=await api('dispatch-notifications/settings',payload);settings=result.settings;},'Dispatch text settings saved.');
    await officeDispatchPresetEditor(root,alive,editor,actions);if(!alive())return;
    if(user.admin){
     const connectionBox=document.createElement('section');connectionBox.className='opsFormBody';connectionBox.id='officeMobizConnection';
     connectionBox.innerHTML=`<h3>Connect Mobiz</h3><p data-mobiz-state role="status">${esc(data.connection.message)}</p><p class="opsHint">Use the Client ID and Client Secret from Mobiz’s API automation screen. Credentials are encrypted on the Operations server and are never returned to this form. The check only verifies credentials; it does not send a text.</p>${window.isSecureContext?`<form id="officeMobizCredentials" autocomplete="off"><label for="mobizClientId">Client ID<input id="mobizClientId" name="client_id" type="password" autocomplete="off" required minlength="8" maxlength="4096" spellcheck="false"></label><label for="mobizClientSecret">Client Secret<input id="mobizClientSecret" name="client_secret" type="password" autocomplete="new-password" required minlength="8" maxlength="4096" spellcheck="false"></label>${actions.replace('Save changes','Save & check connection')}</form><div class="opsButtons"><button type="button" data-mobiz-check ${data.connection.configured?'':'disabled'}>Check saved credentials</button><button type="button" data-mobiz-disconnect ${data.connection.configured?'':'disabled'}>Disconnect Mobiz</button></div>`:'<p>Open OFFICE at <a href="https://operations.coastyfc.com/office">operations.coastyfc.com</a>, or directly on the Operations server, to enter credentials securely.</p>'}<p class="opsHint">Saving a new connection or disconnecting turns automatic texts off and cancels texts still waiting to send. Message wording and history are kept.</p>`;
     root.querySelector('.opsSettingsMain').prepend(connectionBox);
     const credentialsForm=connectionBox.querySelector('form'),state=connectionBox.querySelector('[data-mobiz-state]');let connection=data.connection,connectionBusy=false;
     async function syncConnection(result){
      connection=result;state.textContent=result.message;
      try{
       const latest=await api('dispatch-notifications/settings');if(!alive())return;
       settings=latest.settings;data.service_ready=latest.service_ready;
       for(const key of ['on_way','completed']){form.elements[key+'_enabled'].checked=settings[key+'_enabled'];form.elements[key+'_enabled'].disabled=!latest.service_ready&&!settings[key+'_enabled'];form.elements[key+'_message'].value=settings[key+'_message'];form.elements[key+'_message'].disabled=false;}
       form.querySelector('.opsIncluded span').textContent=latest.service_message;preview();messageEditor.reset();
      }catch(error){
       if(!alive())return;
       // The connection change already succeeded. A failed refresh must not
       // imply that it was not saved or allow editing against a stale revision.
       form.querySelectorAll('input,textarea,button').forEach(control=>control.disabled=true);
       state.textContent=result.message+' Message settings could not be refreshed. Reopen this page before changing automatic texts.';
      }
     }
     async function changeConnection(payload){
      if(connectionBusy)throw Error('Wait for the current connection check to finish.');
      connectionBusy=true;let saved=false;
      const controls=[...form.querySelectorAll('input,textarea,button')].map(control=>[control,control.disabled]);
      controls.forEach(([control])=>control.disabled=true);
      connectionBox.querySelector('[data-mobiz-check]').disabled=connectionBox.querySelector('[data-mobiz-disconnect]').disabled=true;
      try{
       const result=await api('dispatch-notifications/connection',payload);saved=true;
       if(payload.action==='save-check'){credentialsForm.elements.client_id.value='';credentialsForm.elements.client_secret.value='';}
       await syncConnection(result);
      }finally{
       connectionBusy=false;
       if(alive()){
        if(!saved)controls.forEach(([control,disabled])=>control.disabled=disabled);
        connectionBox.querySelector('[data-mobiz-check]').disabled=connectionBox.querySelector('[data-mobiz-disconnect]').disabled=!connection.configured;
       }
      }
     }
     if(credentialsForm){
      editor(credentialsForm,async()=>{
       if(changedForms.has(form)||messageEditor.isBusy())throw Error('Save or discard your message changes before changing the connection.');
       await changeConnection({action:'save-check',revision:connection.revision,client_id:credentialsForm.elements.client_id.value,client_secret:credentialsForm.elements.client_secret.value});
      },'Mobiz credentials saved and verified. No text was sent.');
      for(const action of ['check','disconnect'])connectionBox.querySelector('[data-mobiz-'+action+']').onclick=async()=>{
       if(connectionBusy||messageEditor.isBusy()||changedForms.has(form)||changedForms.has(credentialsForm)){state.textContent='Save or discard your changes before checking or disconnecting.';return;}
       if(action==='disconnect'&&!confirm('Disconnect Mobiz and turn off automatic texts? Message wording and history will be kept.'))return;
       const buttons=[...connectionBox.querySelectorAll('input,button')].map(button=>[button,button.disabled]);buttons.forEach(([button])=>button.disabled=true);state.textContent=action==='check'?'Checking credentials. No text is being sent…':'Disconnecting…';
       try{await changeConnection({action,revision:connection.revision});}
       catch(error){if(alive())state.textContent=error.message;}
       finally{if(alive()){buttons.forEach(([button,disabled])=>button.disabled=disabled);connectionBox.querySelector('[data-mobiz-check]').disabled=connectionBox.querySelector('[data-mobiz-disconnect]').disabled=!connection.configured;}}
      };
     }
    }
    break;
   }
   case 'ops-receipts':case 'ops-jobs':{
    const receipts=card.action==='ops-receipts',path=receipts?'receipt-categories':'workforce/jobs';
    const data=await api(path);if(!alive())return;
    const values=receipts?(data.configured_categories||data.categories.filter(x=>x!=='Multiple Categories')):data.jobs;
    show(`<form id="officeOpsListForm">${actions}<div class="opsFormBody"><h3>${receipts?'Receipt categories / codes':'Scheduling jobs'}</h3>${receipts?'<div class="opsIncluded"><strong>Multiple Categories</strong><span>Always included as the first upload option</span></div>':''}<label for="officeOpsNames">${receipts?'One category or code per line':'One job name per line'}</label><textarea id="officeOpsNames" name="names" rows="9" maxlength="20200">${esc(values.join('\n'))}</textarea><p class="opsHint" id="officeOpsCount"></p></div></form>`,receipts?note('Organize submitted receipts','These categories are available to employees when they upload receipts. Multiple Categories lets an authorized reviewer split the receipt into line items.')+note('Existing receipts stay intact','Changing this list does not change categories or amounts already saved on receipts. Review submissions in Accounting → All receipts.'):note('Used in employee scheduling','Assign these jobs to employees in Staff → Employee profiles & access → Work assignments.')+note('Keep existing assignments','A job used by an employee or a saved shift cannot be removed. The server checks this before saving.'));
    const form=$('officeOpsListForm'),field=$('officeOpsNames');
    const names=()=>[...new Set(field.value.split('\n').map(v=>v.trim()).filter(v=>v&&(!receipts||v!=='Multiple Categories')))];
    const count=()=>{$('officeOpsCount').textContent=names().length+(receipts?' configured categories':' jobs');};form.addEventListener('input',count);count();
    editor(form,async()=>{await api(receipts?'admin/receipt-categories':path,{[receipts?'categories':'jobs']:names()});},receipts?'Receipt categories saved.':'Scheduling jobs saved.');
    break;
   }
   case 'ops-page-colors':{
    const data=await api('page-colors');if(!alive())return;
    const labels={dispatch:'Dispatch',paging:'Paging',receipts:'Receipts & accounting',print:'Dashboard & reports',settings:'Settings',signin:'Sign in'};
    show(`<form id="officeOpsColorForm">${actions}<div class="opsFormBody"><div class="opsSectionHeading"><h3>Operations page colors</h3><button type="button" id="officeOpsDefaults">Restore defaults</button></div><div class="opsColorGrid">${Object.entries(data.pages).map(([name,colors])=>`<fieldset><legend>${esc(labels[name]||name)}</legend>${Object.entries({header:'Header / accent',light:'Light background',dark:'Dark background'}).map(([key,label])=>`<label>${label}<span class="opsColorValue"><input aria-label="${esc(labels[name]||name)} ${label}" type="color" name="${esc(name)}_${key}" value="${esc(colors[key])}"><output data-color-value="${esc(name)}_${key}">${esc(colors[key])}</output></span></label>`).join('')}</fieldset>`).join('')}</div></div></form>`,note('Shared page colors','These colors apply to STORE OPS pages for everyone. Header text automatically adjusts for contrast.')+note('Your OFFICE theme','OFFICE keeps your selected theme. Change your own theme in System → Appearance & themes.')+note('Preview before saving','Restore defaults loads the original colors into this form. Select Save changes to apply them, or Discard changes to keep the saved colors.'));
    const form=$('officeOpsColorForm'),paint=()=>form.querySelectorAll('[data-color-value]').forEach(e=>e.textContent=form.elements[e.dataset.colorValue].value.toUpperCase());form.addEventListener('input',paint);paint();
    const edit=editor(form,async()=>{const pages=Object.fromEntries(Object.keys(data.pages).map(name=>[name,Object.fromEntries(['header','light','dark'].map(key=>[key,form.elements[name+'_'+key].value]))]));await api('page-colors',{pages});},'Page colors saved for all stores.');
    $('officeOpsDefaults').onclick=()=>{for(const [name,colors]of Object.entries(data.defaults))for(const [key,value]of Object.entries(colors))form.elements[name+'_'+key].value=value;paint();edit.mark();};
    break;
   }
   case 'ops-backups':{
    const data=await api('admin/backup-settings');if(!alive())return;
    const cfg=data.config,status=data.status;
    show(`<div class="opsSummaryCards"><div><span>Last backup</span><strong>${status?.verified?'Verified':status?.error?'Needs attention':'No verified backup recorded'}</strong><small>${esc(status?.at||'Create a backup to verify recovery.')}</small></div><div><span>Archived dispatch records</span><strong>${Number(data.journal?.records||0)}</strong><small>${Number(data.journal?.archives||0)} verified archives</small></div></div>${status?.error?`<p class="opsNotice">${esc(status.error)}</p>`:''}<form id="officeOpsBackupForm">${actions}<fieldset class="opsFormBody" ${can('backup_settings')?'':'disabled'}><h3>Backup & archive settings</h3><label>Backup folder on the Operations server<input name="folder" value="${esc(cfg.folder||'')}" placeholder="Full folder path on the server computer"></label><label class="opsCheck"><input type="checkbox" name="enabled" ${cfg.enabled?'checked':''}> Enable automatic backups</label><label class="opsCheck"><input type="checkbox" name="journal_enabled" ${cfg.journal_enabled?'checked':''}> Archive completed dispatch records</label><label>Days before completed records are archived<input type="number" name="journal_days" min="1" max="3650" step="1" required value="${Number(cfg.journal_days||30)}"></label></fieldset></form>${can('create_backups')?'<div class="opsManualBackup"><h3>Create a verified backup</h3><p>Save setting changes before creating a backup.</p><button type="button" id="officeOpsBackupNow">Create backup now</button><p id="officeOpsBackupResult" role="status"></p></div>':''}`,note('One shared server','The folder is on the Operations server, even when OFFICE is running on another computer. Use a folder outside the application and its data folder.')+note('Verified before archiving','Records are archived only after a complete backup and successful read-back checks. Historical reports remain available.')+note('Cloud copies','If this folder is in OneDrive, confirm that OneDrive has finished syncing on the server.')+(data.journal?.status?.error?note('Archive status',data.journal.status.error):''));
    const form=$('officeOpsBackupForm');
    if(can('backup_settings'))editor(form,async()=>{await api('admin/backup-settings',{folder:form.elements.folder.value.trim(),enabled:form.elements.enabled.checked,journal_enabled:form.elements.journal_enabled.checked,journal_days:Number(form.elements.journal_days.value)});},'Backup settings saved.');
    else form.querySelector('.opsSaveBar').remove();
    const button=$('officeOpsBackupNow');if(button)button.onclick=async()=>{
     if(unfinished()){posMessage('Save or discard your current changes before creating a backup.');return;}
     button.disabled=true;$('officeOpsBackupResult').textContent='Creating and verifying the backup…';
     try{const result=await api('admin/backup-now',{});if(alive())$('officeOpsBackupResult').textContent=result.verified?'Backup created and verified.':'Backup request completed.';}
     catch(error){if(alive())$('officeOpsBackupResult').textContent=error.message;}finally{if(alive())button.disabled=false;}
    };
    break;
   }
   case 'ops-vehicles':{
    const data=await api('vehicles');if(!alive())return;
    show('<div class="opsFormBody"><h3>Add a dispatch vehicle</h3><form id="officeOpsVehicleForm"><div class="opsInlineForm"><label>Vehicle name<input name="name" maxlength="80" required placeholder="For example, Truck 2"></label><button type="submit" class="primary">Add vehicle</button><button type="button" data-discard-vehicle>Discard</button></div><p data-vehicle-status role="status"></p></form><h3>Available vehicles</h3><ul class="opsNameList" id="officeOpsVehicleList"></ul></div>',note('Used by dispatch','These vehicles are available when scheduling pickups and deliveries.')+note('Existing appointments','Adding a vehicle keeps all current and historical vehicle assignments intact.'));
    const list=$('officeOpsVehicleList'),form=$('officeOpsVehicleForm'),field=form.elements.name,status=form.querySelector('[data-vehicle-status]');
    const names=[...data.vehicles],render=()=>{list.innerHTML=names.map(name=>`<li><span aria-hidden="true">▰</span> ${esc(name)}</li>`).join('')||'<li>No vehicles added yet.</li>';};render();
    form.querySelector('[data-discard-vehicle]').onclick=()=>{form.reset();status.textContent='Changes discarded.';posMessage('Changes discarded.');};
    form.oninput=()=>{if(!field.value)changedForms.delete(form);};
    form.onsubmit=async event=>{
     event.preventDefault();const name=field.value.trim();if(!name)return;const buttons=[...form.querySelectorAll('button,input')];buttons.forEach(e=>e.disabled=true);
     try{await api('vehicle',{name});if(!alive())return;names.push(name);names.sort();render();form.reset();changedForms.delete(form);status.textContent='Vehicle added.';}
     catch(error){if(alive()){status.textContent='Not added. '+error.message;changedForms.set(form,name);}}finally{if(alive())buttons.forEach(e=>e.disabled=false);}
    };
    break;
   }
   case 'ops-recent-changes':{
    show('<div class="opsFormBody"><div class="opsSectionHeading"><h3>Recent activity</h3><button type="button" id="officeOpsAuditRefresh">Refresh</button></div><label>Find a change<input type="search" id="officeOpsAuditSearch" placeholder="Search user, action or date"></label><p id="officeOpsAuditStatus" role="status"></p><div class="opsTableWrap"><table><thead><tr><th>Date & time</th><th>User</th><th>Change</th></tr></thead><tbody id="officeOpsAuditRows"></tbody></table></div></div>',note('Retained audit history','The latest 100 changes recorded by Operations appear here. This view is read-only.')+note('Across all stores','This activity is shared across the organization and is not limited by the store picker.'));
    let rows=[];const render=()=>{const q=$('officeOpsAuditSearch').value.toLowerCase(),filtered=rows.filter(r=>[r.at,r.actor,r.action].some(v=>String(v).toLowerCase().includes(q)));$('officeOpsAuditRows').innerHTML=filtered.map(r=>`<tr><td>${esc(r.at.replace('T',' '))}</td><td>${esc(r.actor)}</td><td>${esc(r.action)}</td></tr>`).join('')||'<tr><td colspan="3">No matching changes.</td></tr>';$('officeOpsAuditStatus').textContent=`${filtered.length} of ${rows.length} recent changes`;};
    const refresh=async()=>{const button=$('officeOpsAuditRefresh');button.disabled=true;try{const result=await api('audit');if(alive()){rows=result;render();}}catch(error){if(alive())$('officeOpsAuditStatus').textContent=error.message;}finally{if(alive())button.disabled=false;}};
    $('officeOpsAuditSearch').oninput=render;$('officeOpsAuditRefresh').onclick=refresh;await refresh();break;
   }
   case 'ops-updates':await officeOpsUpdates(view,show,note,alive);break;
  }
 }catch(error){if(alive()){content.innerHTML=`<p role="alert">${esc(error.message)}</p><button type="button" data-ops-retry>Retry loading settings</button>`;content.querySelector('button').onclick=()=>{officeOpsSettingsClose();officeOpsSettingsOpen(card);};}}
 finally{if(alive())content.setAttribute('aria-busy','false');}
}

async function officeOpsUpdates(view,show,note,alive){
 const data=await api('updates');if(!alive())return;
 let version=null,busy=false,unlockUntil=0;
 show(`<div class="opsSummaryCards"><div><span>Operations server</span><strong>${esc(data.current)}</strong><small>Installed version</small></div><div><span>Last update</span><strong>${esc(data.last?.version||'No update recorded')}</strong><small>${esc(data.last?.error||data.last?.at||'')}</small></div></div><div class="opsFormBody"><h3>Check & coordinate an update</h3><p>Notify connected users and wait for their work to be saved before the server restarts.</p><div class="opsButtons">${can('check_updates')?'<button type="button" id="officeOpsCheckUpdate">Check for server update</button>':''}${can('install_updates')?'<button type="button" class="primary" id="officeOpsInstall" hidden>Notify users & update when ready</button>':''}</div><p id="officeOpsUpdateStatus" role="status">${data.launcher?'Ready to check for updates.':'Start the server with its launcher to enable update installation.'}</p><pre id="officeOpsReleaseNotes"></pre></div>${user.admin?'<div class="opsFormBody"><h3>Connected users</h3><p>Your current connection is excluded. Other active connections must finish their work before installation.</p><div id="officeOpsConnections" role="status">Loading connections…</div></div>':''}<details class="opsFormBody"><summary>Update source</summary><p>Repository: <strong id="officeOpsRepository">${esc(data.repository)}</strong></p>${can('configure_updates')?'<button type="button" id="officeOpsUnlock">Change update source…</button><form id="officeOpsRepoForm" hidden><label>Repository<input name="repository" required></label><div class="opsButtons"><button type="submit">Save update source</button><button type="button" data-cancel-repository>Discard</button></div><p data-repository-status role="status"></p></form>':''}</details>`,note('Shared server update','This updates Operations for all stores. Keep this page open while the update is coordinated. Saved operational data is retained.')+note('Updates on this computer','To check the OFFICE application itself, use Check for Update in Terminal setup.')+note('Before installing','Save or discard all open edits. Connected staff receive a notice and can finish their current tasks.'));
 const install=$('officeOpsInstall'),check=$('officeOpsCheckUpdate'),status=$('officeOpsUpdateStatus');
 if(check)check.onclick=async()=>{if(busy)return;busy=true;check.disabled=true;version=null;if(install)install.hidden=true;status.textContent='Checking for an update…';try{const result=await api('update-check',{});if(!alive())return;version=result.available?result.latest:null;status.textContent=version?`Version ${version} is available.`:`You are up to date (version ${result.current}).`;$('officeOpsReleaseNotes').textContent=result.notes||'';if(install){install.hidden=!version;install.disabled=!data.launcher;}}catch(error){if(alive())status.textContent=error.message;}finally{busy=false;if(alive())check.disabled=false;}};
 if(install)install.onclick=async()=>{
  if(busy||!version)return;if(unfinished()){posMessage('Save or discard your current work before requesting an update.');return;}
  if(!confirm('Notify connected users, wait for their work to be saved, then install the Operations server update and restart?'))return;
  busy=true;install.disabled=true;
  try{flow=await api('update-flow/start',{version,ready:true});if(flow.receipt)sessionStorage.setItem('yfc-pos-update-receipt',flow.receipt);flowSeen=flow.id;showFlow(true);}
  catch(error){if(alive())status.textContent=error.message;}finally{busy=false;if(alive())install.disabled=false;}
 };
 async function connections(){if(!alive()||!user.admin)return;try{const result=await api('admin/update-connections');if(alive())$('officeOpsConnections').innerHTML=`<p><strong>${Number(result.other_connections)} other active connection(s)</strong></p>`+(result.connections||[]).map(p=>`<div class="opsConnectionRow"><strong>${esc(p.name)}</strong><span>${esc(p.kind)} · ${p.current?'This connection':esc(p.status)}</span></div>`).join('');}catch(error){if(alive())$('officeOpsConnections').textContent=error.message;}}
 await connections();if(!alive())return;view.timer=setInterval(connections,15000);
 const unlock=$('officeOpsUnlock');if(!unlock)return;
 const form=$('officeOpsRepoForm'),field=form.elements.repository,repoStatus=form.querySelector('[data-repository-status]');field.value=data.repository;
 const lock=()=>{form.reset();field.value=data.repository;changedForms.delete(form);form.hidden=true;unlock.hidden=false;unlockUntil=0;};
 form.querySelector('[data-cancel-repository]').onclick=lock;
 unlock.onclick=()=>{
  const dialog=document.createElement('dialog');dialog.className='opsUnlockDialog';dialog.innerHTML='<form><h2>Administrator approval</h2><p>Authorize one update source change, valid for five minutes.</p><label>Administrator username<input name="name" autocomplete="username" required></label><label>Administrator password<input name="password" type="password" autocomplete="current-password" required></label><p role="status"></p><div class="opsButtons"><button type="submit">Unlock</button><button type="button" data-close>Cancel</button></div></form>';
  view.root.append(dialog);const approval=dialog.querySelector('form');dialog.onclose=()=>{approval.reset();changedForms.delete(approval);dialog.remove();};dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  approval.onsubmit=async event=>{event.preventDefault();const payload=Object.fromEntries(new FormData(approval)),buttons=[...approval.querySelectorAll('button,input')];buttons.forEach(e=>e.disabled=true);try{await api('repository-unlock',payload);if(alive()){unlockUntil=Date.now()+300000;form.hidden=false;unlock.hidden=true;field.focus();repoStatus.textContent='Unlocked for one change, for up to five minutes.';}dialog.close();}catch(error){approval.querySelector('[role=status]').textContent=error.message;approval.elements.password.value='';}finally{buttons.forEach(e=>e.disabled=false);}};
 };
 form.onsubmit=async event=>{event.preventDefault();if(Date.now()>unlockUntil){repoStatus.textContent='Approval expired. Discard and unlock again.';return;}const repository=field.value.trim(),buttons=[...form.querySelectorAll('button,input')];buttons.forEach(e=>e.disabled=true);try{await api('update-config',{repository});if(!alive())return;data.repository=repository;$('officeOpsRepository').textContent=repository;version=null;if(install)install.hidden=true;$('officeOpsReleaseNotes').textContent='';status.textContent='Update source saved. Check again for updates.';lock();}catch(error){if(alive())repoStatus.textContent=error.message;}finally{buttons.forEach(e=>e.disabled=false);}};
}

// The existing shared update monitor retains readiness, reconnect and completion handling.
// Add requester controls so OFFICE can cancel a waiting server update, just like OPS.
if(officeMode){
 const priorShowFlow=showFlow;
 showFlow=function(...args){
  priorShowFlow(...args);if(!flow)return;
  let people=$('officeOpsUpdatePeople'),cancel=$('officeOpsCancelUpdate');
  if(!people){people=document.createElement('div');people.id='officeOpsUpdatePeople';$('updateText').after(people);cancel=document.createElement('button');cancel.type='button';cancel.id='officeOpsCancelUpdate';cancel.textContent='Cancel update request';$('updateDone').before(cancel);}
  people.hidden=!flow.requester;people.innerHTML=flow.requester?(flow.connections||[]).map(p=>`<p>${esc(p.name)} · ${esc(p.status)}</p>`).join(''):'';
  cancel.hidden=!flow.requester||flow.phase!=='waiting';cancel.disabled=false;
  if(flow.requester&&flow.active){$('updateMinimize').hidden=true;$('updateReady').hidden=true;$('updateText').textContent=flow.phase==='preparing'?'Downloading and verifying the update. Other users can finish their current tasks.':flow.phase==='applying'?'Everyone is ready. Installing and restarting the server…':`Waiting for ${Number(flow.waiting||0)} other active connection(s). Installation starts automatically when everyone is ready.`;}
  cancel.onclick=async()=>{cancel.disabled=true;try{await api('update-flow/cancel',{id:flow.id});await pollFlow();}catch(error){$('updateText').textContent=error.message;}finally{cancel.disabled=false;}};
 };
}
