// Shared Operations settings, rendered directly in OFFICE with its current theme.
let officeOpsSettingsView=null;
let officeEmployeeTarget=null;
if(officeMode)officeEditUser=async function(name){
 if(!navigationAllowed()||unfinished()){posMessage('Save or discard your current work first.');return;}
 officeEmployeeTarget=name;try{await officeAction('user-setup');}finally{officeEmployeeTarget=null;}
};
function officeDispatchMessagePreview(message,contactNote,event=''){
 let text=message.replaceAll('{customer}','Jordan').replaceAll('{type}','pickup').replaceAll('{date}','12/15/2026').replaceAll('{time}','9:00 AM').replaceAll('{end_time}','10:00 AM').replaceAll('{address}','123 Sample Street, Gulfport, MS 39501').trim();
 if(event==='scheduled'){
  const details=[];
  if(!message.includes('{date}'))details.push('Date: 12/15/2026');
  if(!message.includes('{time}')||!message.includes('{end_time}'))details.push('Time: 9:00 AM–10:00 AM');
  if(!message.includes('{address}'))details.push('Address: 123 Sample Street, Gulfport, MS 39501');
  if(details.length)text+='\n'+details.join('\n');
 }
 return !contactNote||text.endsWith(contactNote)?text:[text,contactNote].filter(Boolean).join('\n\n');
}
async function officeDispatchPresetEditor(root,alive,editor,actions){
 const data=await api('dispatch-notifications/presets');if(!alive())return;
 let presets=data.presets,selected='',editing=null,deleting=false;
 const section=document.createElement('section');section.id='officeDispatchPresets';
 section.innerHTML=`<div class="opsFormBody"><h3>Driver message presets</h3><p>Add reusable messages for the reservation’s <strong>Text customer…</strong> button. Drivers select from these prewritten messages. Every text automatically ends with instructions to call the store to contact their driver. These messages are sent manually.</p><div class="dispatchPresetList" aria-label="Saved message presets"></div><div class="opsButtons"><button type="button" data-preset-new>New preset</button><button type="button" data-preset-edit>✎ Edit</button><button type="button" data-preset-copy>×2 Copy</button><button type="button" data-preset-delete>🗑 Delete</button></div><p role="status" data-preset-status></p></div><form id="officeDispatchPresetForm">${actions.replace('Save changes','Add preset')}<div class="opsFormBody"><h4 data-preset-heading>Add a preset</h4><label for="dispatchPresetName">Preset name<input id="dispatchPresetName" name="preset_name" maxlength="80" required placeholder="For example: Arrival delayed"></label><label for="dispatchPresetMessage">Message<textarea id="dispatchPresetMessage" name="preset_message" rows="4" maxlength="1000" required placeholder="Hi {customer}, our team is running a little behind for your {type}. We’ll keep you updated."></textarea></label><p class="opsHint">Use {customer} for the customer’s name and {type} for pickup or delivery. Up to 1,000 characters.</p><strong>Sample preview</strong><p class="dispatchMessagePreview" data-preset-preview></p></div></form>`;
 root.querySelector('.opsSettingsMain').append(section);
 const form=section.querySelector('form'),status=section.querySelector('[data-preset-status]'),name=form.elements.preset_name,message=form.elements.preset_message;
 function preview(){section.querySelector('[data-preset-preview]').textContent=officeDispatchMessagePreview(message.value,data.contact_note);}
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
   try{await save();if(!alive())return;controls.forEach(([e,disabled])=>e.disabled=disabled);capture();changedForms.delete(form);saveButton.disabled=discard.disabled=true;form.dispatchEvent(new Event('ops-saved'));status.textContent=message;posMessage(message);const employeeStatus=root.querySelector('[data-employee-status]');if(employeeStatus&&![...root.querySelectorAll('form')].some(f=>changedForms.has(f)))employeeStatus.textContent='';}
   catch(error){if(alive()){controls.forEach(([e,disabled])=>e.disabled=disabled);changedForms.set(form,snapshot(form));saveButton.disabled=discard.disabled=false;status.textContent='Not saved. '+error.message;}}
   finally{busy=false;}
  };
  return {mark,isBusy:()=>busy,reset(){capture();changedForms.delete(form);mark();}};
 }
 try{
  switch(card.action){
   case 'roles':await officeRolesSettings(view,show,note,alive,editor,actions);break;
   case 'user-setup':await officeEmployeeSettings(view,show,note,alive,editor,actions);break;
   case 'ops-notifications':{
    const data=await api('dispatch-notifications/settings');if(!alive())return;
    let settings=data.settings;
    show(`<form id="officeDispatchMessages">${actions}<div class="opsFormBody"><h3>Pickup & delivery texts</h3><div class="opsIncluded"><strong>Mobiz · sms.coastyfc.com</strong><span>${esc(data.service_message)}</span></div>${[['scheduled','Appointment confirmation','Once when a pickup or delivery is first scheduled, including manually added appointments and approved online requests. Later edits or status changes will not send another automatic confirmation.'],['on_way','On our way','Once per reservation when a staff member selects In Route / In Progress. Changing the status back will not send it again.'],['completed','Thank you','Once per reservation when a staff member selects Completed. Changing the status back will not send it again.']].map(([key,title,help])=>`<fieldset class="dispatchMessageEditor"><legend>${title}</legend><label class="dispatchMessageToggle"><input type="checkbox" name="${key}_enabled" ${settings[key+'_enabled']?'checked':''} ${data.service_ready||settings[key+'_enabled']?'':'disabled'}> Send automatically</label><p class="opsHint">${help}</p><label for="dispatch_${key}">Message</label><textarea id="dispatch_${key}" name="${key}_message" rows="4" maxlength="1000" required>${esc(settings[key+'_message'])}</textarea><p class="opsHint">Use {customer} for the customer’s name and {type} for pickup or delivery. Use {date}, {time} and {end_time} for the appointment date and scheduled time window (store local time). Use {address} for the full pickup or delivery address. Confirmation texts always include the date, time window and address; any missing details are added below your wording. Store contact instructions are automatically added at the end.</p><strong>Sample preview</strong><p class="dispatchMessagePreview" data-preview="${key}"></p></fieldset>`).join('')}</div></form>`,note('Messages follow the appointment','These settings apply to dispatch across all stores. Saving settings does not text past appointments. Each automatic message is sent once for that appointment’s milestone.')+note('Before sending again','Resend confirmation is available to staff who can create appointments or approve requests. Confirmation, On Our Way and Thank You texts warn staff when that message has already been sent or sending is uncertain. Staff choose whether to resend. A message still waiting to send cannot be duplicated.')+note('Phone calls','Recorded calls are planned for a later step. The Call button continues to open a normal call so staff can speak or leave voicemail.')+note('Connect Mobiz','An administrator connects the account using the secure fields on this page. Review the messages and arrange a test before enabling automatic texts. Credential verification does not send a text or confirm delivery.'));
    const form=root.querySelector('#officeDispatchMessages');
    form.querySelector('.opsFormBody').insertAdjacentHTML('beforeend',`<fieldset class="dispatchMessageEditor"><legend>Appointment cancellation</legend><label class="dispatchMessageToggle"><input type="checkbox" name="canceled_enabled" ${settings.canceled_enabled?'checked':''} ${data.service_ready||settings.canceled_enabled?'':'disabled'}> Send automatically</label><p class="opsHint">The first cancellation asks staff for a reason before saving. Both reasons share one automatic text per reservation. Saving again, changing the reason or canceling again will not send another automatic text. Existing canceled appointments will not be texted.</p>${[['canceled_customer','Customer Requested Cancel'],['canceled_store','Canceled by Store']].map(([key,title])=>`<label for="dispatch_${key}">${title}</label><textarea id="dispatch_${key}" name="${key}_message" rows="4" maxlength="1000" required>${esc(settings[key+'_message'])}</textarea><strong>Sample preview</strong><p class="dispatchMessagePreview" data-preview="${key}"></p>`).join('')}<p class="opsHint">Use {customer}, {type}, {date}, {time}, {end_time} and {address}. Store contact instructions are added automatically. Request dates may be blank until scheduled.</p></fieldset>`);
    const preview=()=>{for(const key of ['scheduled','on_way','completed','canceled_customer','canceled_store'])root.querySelector(`[data-preview=${key}]`).textContent=officeDispatchMessagePreview(form.elements[key+'_message'].value,data.contact_note,key);};
    form.addEventListener('input',preview);preview();
    const messageEditor=editor(form,async()=>{const payload={revision:settings.revision,canceled_enabled:form.elements.canceled_enabled.checked};for(const key of ['scheduled','on_way','completed'])payload[key+'_enabled']=form.elements[key+'_enabled'].checked;for(const key of ['scheduled','on_way','completed','canceled_customer','canceled_store'])payload[key+'_message']=form.elements[key+'_message'].value;const result=await api('dispatch-notifications/settings',payload);settings=result.settings;},'Dispatch text settings saved.');
    await officeDispatchPresetEditor(root,alive,editor,actions);if(!alive())return;
    await officeAppointmentSurveyEditor(root,alive,editor,actions);if(!alive())return;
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
       for(const key of ['scheduled','on_way','completed','canceled']){form.elements[key+'_enabled'].checked=settings[key+'_enabled'];form.elements[key+'_enabled'].disabled=!latest.service_ready&&!settings[key+'_enabled'];}
       for(const key of ['scheduled','on_way','completed','canceled_customer','canceled_store']){form.elements[key+'_message'].value=settings[key+'_message'];form.elements[key+'_message'].disabled=false;}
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
   case 'ops-jobs':await officeJobSettings(view,show,note,alive,editor,actions);break;
   case 'ops-receipts':{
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
   case 'ops-mobile':{
    const data=await api('mobile-settings');if(!alive())return;let revision=data.revision;
    show(`<form id="officeMobileSettings">${actions}<div class="opsFormBody"><h3>Mobile splash video</h3><label class="opsCheck"><input type="checkbox" name="intro_enabled" ${data.intro_enabled?'checked':''}> Show the splash video in mobile view</label><p class="opsHint">Off by default. When off, phones go directly to sign-in and do not load or play the splash video. Desktop login video is unchanged.</p></div></form>`,note('All mobile devices','This setting applies to STORE OPS in mobile view. Devices use the saved setting the next time they open the app.')+note('Faster sign-in','Leave the splash video off to go directly to the staff PIN keypad.'));
    const form=$('officeMobileSettings');editor(form,async()=>{const result=await api('mobile-settings',{revision,intro_enabled:form.elements.intro_enabled.checked});revision=result.revision;},'Mobile settings saved.');break;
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

async function officeJobSettings(view,show,note,alive,editor,actions){
 let data=await api('workforce/jobs');if(!alive())return;
 show(`<div class="officeRoleWorkspace"><aside class="officeRoleDirectory"><h3>Jobs</h3><label>Find a job<input type="search" data-job-search placeholder="Search job names"></label><label class="opsCheck"><input type="checkbox" data-job-show-removed> Show removed jobs</label><div class="officeRoleList" data-job-list></div><div class="opsButtons"><button type="button" data-job-new>New job</button><button type="button" data-job-refresh>Refresh</button></div></aside><section class="officeEmployeeEditor"><form id="officeJobForm">${actions}<div class="opsFormBody"><h3 data-job-heading>New job</h3><label>Job name<input name="job_name" maxlength="80" required placeholder="For example, Cashier or Driver"></label><p data-job-usage class="opsHint"></p><p class="opsHint">Job assignments do not grant permissions. Use Roles & permissions to control access.</p><div class="opsButtons"><button type="button" data-job-remove>Remove job</button><button type="button" data-job-restore>Restore job</button></div></div></form><p class="opsFormBody" data-job-status role="status"></p></section></div>`,note('One shared job list','Choose these jobs in Employee profiles & access → Work assignments. An employee can have multiple jobs and one primary job.')+note('Permission-controlled','Administrators and users with Manage staff schedules can create, edit, remove and restore jobs.')+note('History stays intact','Renaming a job updates its current assignment choices. Saved shifts keep their recorded job names. Removing a job keeps existing assignments and history, but prevents new assignments and new shifts for that job.'));
 const root=view.root,form=root.querySelector('#officeJobForm'),name=form.elements.job_name,list=root.querySelector('[data-job-list]'),search=root.querySelector('[data-job-search]'),removed=root.querySelector('[data-job-show-removed]'),status=root.querySelector('[data-job-status]');
 let selected=null,busy=false;
 const current=()=>data.catalog.find(job=>job.id===selected);
 function render(){
  list.innerHTML=data.catalog.filter(job=>(job.active||removed.checked)&&job.name.toLowerCase().includes(search.value.trim().toLowerCase())).map(job=>`<button type="button" data-job-id="${job.id}" aria-pressed="${selected===job.id}"><strong>${esc(job.name)}</strong><span>${job.active?'Active':'Removed'} · ${job.assigned} assigned employees</span></button>`).join('')||'<p>No matching jobs. Select New job to add one.</p>';
  for(const button of list.querySelectorAll('button'))button.onclick=()=>{if(clean())choose(Number(button.dataset.jobId));};
  root.querySelector('[data-job-remove]').disabled=busy||!current()?.active;
  root.querySelector('[data-job-restore]').disabled=busy||!current()||current().active;
 }
 function fields(){const job=current();name.value=job?.name||'';root.querySelector('[data-job-heading]').textContent=job?'Edit job':'New job';form.querySelector('[data-ops-save]').textContent=job?'Save job':'Add job';root.querySelector('[data-job-usage]').textContent=job?`${job.active?'Active':'Removed'} · ${job.assigned} assigned employees · ${job.shifts} saved shifts. Existing records remain linked.`:'Create a job to make it available in employee assignment dropdowns.';}
 const edit=editor(form,async()=>{const job=current(),result=await api('workforce/jobs',job?{action:'edit',id:job.id,revision:job.revision,name:name.value}:{action:'add',name:name.value});if(!alive())return;selected=job?.id||result.catalog.find(j=>j.name===name.value.trim())?.id;data=result;fields();render();},'Job saved. Existing history was preserved.');
 form.addEventListener('ops-saved',render);
 function clean(){if(busy||edit.isBusy())return false;if(changedForms.has(form)){status.textContent='Save or discard your job changes first.';return false;}status.textContent='';return true;}
 function choose(id){selected=id;fields();edit.reset();render();}
 search.oninput=render;removed.onchange=render;
 root.querySelector('[data-job-new]').onclick=()=>{if(clean()){choose(null);name.focus();}};
 root.querySelector('[data-job-refresh]').onclick=async()=>{if(!clean())return;busy=true;try{const result=await api('workforce/jobs');if(!alive())return;data=result;choose(data.catalog.some(j=>j.id===selected)?selected:null);status.textContent='Job list refreshed.';}catch(error){if(alive())status.textContent=error.message;}finally{busy=false;if(alive())render();}};
 async function change(action){
  if(!clean())return;const job=current();if(!job)return;
  if(action==='remove'&&!confirm('Remove “'+job.name+'” from new job choices? Existing employee assignments, saved shifts, timecards and reports will be kept.'))return;
  busy=true;const controls=[...form.querySelectorAll('input,button')].map(e=>[e,e.disabled]);controls.forEach(([e])=>e.disabled=true);render();
  try{const result=await api('workforce/jobs',{action,id:job.id,revision:job.revision});if(!alive())return;data=result;controls.forEach(([e,disabled])=>e.disabled=disabled);choose(action==='remove'?null:job.id);status.textContent=action==='remove'?'Job removed from new choices. All existing records were kept.':'Job restored to active choices.';}
  catch(error){if(alive()){controls.forEach(([e,disabled])=>e.disabled=disabled);status.textContent=error.message;}}
  finally{busy=false;if(alive())render();}
 }
 root.querySelector('[data-job-remove]').onclick=()=>change('remove');root.querySelector('[data-job-restore]').onclick=()=>change('restore');choose(null);
}

async function officeEmployeeSettings(view,show,note,alive,editor,actions){
 const directory=await api('admin/users');if(!alive())return;
 const root=view.root;root.classList.add('officeEmployeeSettings');
 show(`<div class="officeRoleWorkspace"><aside class="officeRoleDirectory"><h3 data-directory-title>Employees</h3>${can('manage_users')?'<button type="button" data-archive-directory>Archived employees</button>':''}<label for="officeEmployeeSearch">Find an employee<input id="officeEmployeeSearch" type="search" placeholder="Search names"></label><div class="officeRoleList" data-employee-list></div>${can('manage_users')?'<button type="button" data-add-employee>Add users & assign roles</button>':''}</aside><section class="officeEmployeeEditor"><div class="opsFormBody"><h3 data-employee-name></h3><p class="opsHint" data-employee-kind></p><button type="button" data-archive-action hidden>Archive employee</button><nav class="officeEmployeeTabs"  aria-label="Employee settings"></nav><p data-employee-status role="status"></p></div><div data-employee-pane></div></section></div>`,note('One shared employee record','Profiles, roles, PINs and work assignments are shared with DESK and STORE OPS. Existing history stays connected to the employee.')+note('Save each section','Profile details, contact details, access, work assignments and security have their own Save and Discard controls.')+note('Permission-based access','You see only the settings you are allowed to manage. Administrators retain full access.'));
 const search=root.querySelector('#officeEmployeeSearch'),list=root.querySelector('[data-employee-list]'),tabs=root.querySelector('.officeEmployeeTabs'),pane=root.querySelector('[data-employee-pane]'),status=root.querySelector('[data-employee-status]');
 let person=null,activeTab='',loading=false,version=0;
 const clean=()=>{if(loading||[...root.querySelectorAll('form')].some(form=>changedForms.has(form))||writeCount){status.textContent='Save or discard your current employee changes first.';return false;}status.textContent='';return true;};
 function renderList(){list.innerHTML=directory.users.filter(p=>p.name.toLowerCase().includes(search.value.trim().toLowerCase())).map(p=>`<button type="button" data-office-employee="${esc(p.name)}" aria-pressed="${person?.name===p.name}"><strong>${esc(p.name)}</strong><span>${p.admin?'Administrator':'Employee'}</span></button>`).join('')||'<p>No matching employees.</p>';for(const button of list.querySelectorAll('button'))button.onclick=()=>{if(clean())choose(directory.users.find(p=>p.name===button.dataset.officeEmployee));};}
 const clearEmployeeNotice=()=>{if(![...pane.querySelectorAll('form')].some(f=>changedForms.has(f)))status.textContent='';};pane.addEventListener('input',clearEmployeeNotice);pane.addEventListener('change',clearEmployeeNotice);
 search.oninput=renderList;root.querySelector('[data-add-employee]')?.addEventListener('click',()=>{if(clean())officeAction('users');});
 function allowed(){return [['profile','Profile',can('rename_users')&&(!person.admin||user.admin)],['access','Access',can('manage_users')],['startup','STORE OPS start',can('manage_users')&&(!person.admin||user.admin)],['work','Work assignments',can('manage_staff_schedule')],['security','Password & PIN',can('reset_passwords')&&(!person.admin||user.admin)]].filter(x=>x[2]);}
 let archived=false;
 const switcher=root.querySelector('[data-archive-directory]'),archiveButton=root.querySelector('[data-archive-action]');
 async function openDirectory(next,message=''){
  loading=true;
  try{
   const result=await api(next?'admin/archived-employees':'admin/users');
   if(!alive())return;
   directory.users=result.users;archived=next;search.value='';
   root.querySelector('[data-directory-title]').textContent=next?'Archived employees':'Employees';
   switcher.textContent=next?'Active employees':'Archived employees';
   root.querySelector('[data-add-employee]').hidden=next;
   loading=false;choose(directory.users[0]);status.textContent=message;
  }catch(error){status.textContent=error.message;loading=false;}
 }
 if(switcher)switcher.onclick=()=>{if(clean())openDirectory(!archived);};
 archiveButton.onclick=async()=>{
  if(!clean()||!person)return;
  const {name,account}=person;
  if(!confirm(archived?'Restore '+name+' with their previous permissions and sign-in credentials?':'Archive '+name+'? They will be signed out and unable to sign in. Their records and existing shifts will be kept.'))return;
  loading=true;archiveButton.disabled=true;
  try{
   await api('admin/employee-archive',{name,account,action:archived?'restore':'archive'});
   if(alive())await openDirectory(archived,name+(archived?' restored.':' archived.'));
  }catch(error){status.textContent=error.message;}
  finally{loading=false;archiveButton.disabled=false;}
 };
 function choose(target){
  person=target;renderList();
  archiveButton.hidden=!can('manage_users')||!person||!!person.admin||person.name===user.name;
  archiveButton.textContent=archived?'Restore employee':'Archive employee';
  if(archived||!person){
   ++version;tabs.replaceChildren();pane.replaceChildren();
   root.querySelector('[data-employee-name]').textContent=person?.name||(archived?'No archived employees':'No employees');
   root.querySelector('[data-employee-kind]').textContent=person?'Archived by '+person.actor+' on '+new Date(person.archived_at).toLocaleString()+'. Sign-in is disabled.':'';
   return;
  }
  root.querySelector('[data-employee-name]').textContent=person.name;root.querySelector('[data-employee-kind]').textContent=person.admin?'Administrator · full application access':'Employee · shared account';const options=allowed();tabs.innerHTML=options.map(([key,title])=>`<button type="button" data-employee-tab="${key}">${title}</button>`).join('');for(const button of tabs.querySelectorAll('button'))button.onclick=()=>{if(clean())openPane(button.dataset.employeeTab);};openPane(options.some(x=>x[0]===activeTab)?activeTab:options[0]?.[0]);}
 const field=(key,label,value='',type='text',extra='')=>`<label>${label}<input name="${key}" type="${type}" value="${esc(value)}" ${extra}></label>`;
 const formMarkup=(id,title,body,save='Save changes')=>`<form id="${id}">${actions.replace('Save changes',save)}<div class="opsFormBody"><h4>${title}</h4>${body}</div></form>`;
 function otherEdits(form){if([...pane.querySelectorAll('form')].some(f=>f!==form&&changedForms.has(f)))throw Error('Save or discard changes in the other section first.');}
 async function openPane(key){
  const own=++version,target=person;activeTab=key;loading=true;for(const form of pane.querySelectorAll('form'))changedForms.delete(form);pane.innerHTML='<p class="opsFormBody" role="status">Loading employee settings…</p>';for(const button of tabs.querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.dataset.employeeTab===key));
  const current=()=>alive()&&version===own&&person===target;
  try{
   if(key==='profile'){
    const [identity,contact]=await Promise.all([api('admin/user-identity?name='+encodeURIComponent(person.name)),api('admin/office-user-details?name='+encodeURIComponent(person.name))]);if(!current())return;
    pane.innerHTML=formMarkup('officeEmployeeIdentity','Login & legal name',`<div class="officeEmployeeFields">${[['username','Login user name'],['first','First name'],['middle','Middle name'],['last','Last name']].map(([k,label])=>field(k,label,identity[k],'text',`maxlength="80" ${k==='username'?'required':''}`)).join('')}</div>`,'Save profile')+formMarkup('officeEmployeeContact','Contact details',`<div class="officeEmployeeFields">${[['employee_code','Employee code'],['gender','Gender'],['address1','Address line 1'],['address2','Address line 2'],['city','City'],['region','State / province'],['postal','Postal code'],['country','Country'],['phone','Primary phone'],['alternate_phone','Alternate phone'],['email','Email'],['birthday','Birthday']].map(([k,label])=>field(k,label,contact[k]||'',k==='birthday'?'date':k==='email'?'email':k.includes('phone')?'tel':'text','maxlength="300"')).join('')}</div>`,'Save contact details')+formMarkup('officeEmployeeDisplay','Display name',field('new_name','Name shown in the application',person.name,'text','required maxlength="80"')+'<p class="opsHint">Existing records stay linked to this employee when the display name changes.</p>','Save display name');
    const identityForm=pane.querySelector('#officeEmployeeIdentity'),contactForm=pane.querySelector('#officeEmployeeContact'),displayForm=pane.querySelector('#officeEmployeeDisplay');
    editor(identityForm,async()=>{await api('admin/user-identity',{name:person.name,...Object.fromEntries(['username','first','middle','last'].map(k=>[k,identityForm.elements[k].value]))});},'Employee profile saved.');
    let revision=contact.revision;editor(contactForm,async()=>{const result=await api('admin/office-user-details',{name:person.name,revision,...Object.fromEntries([...contactForm.elements].filter(e=>e.name).map(e=>[e.name,e.value]))});revision=result.revision;},'Contact details saved.');
    editor(displayForm,async()=>{otherEdits(displayForm);const result=await api('admin/rename-user',{name:person.name,new_name:displayForm.elements.new_name.value});person.name=displayForm.elements.new_name.value.trim();if(result.signed_in_name){user.name=result.signed_in_name;$('cashier').textContent=user.name;}root.querySelector('[data-employee-name]').textContent=person.name;renderList();},'Display name saved. Existing records stay linked.');
   }else if(key==='access'){
    const [roles,catalog]=await Promise.all([api('roles'),api('admin/permission-catalog')]);if(!current())return;
    const assigned=roles.assignments[person.name],role=roles.roles.find(r=>r.id===assigned);
    if(person.admin&&(!user.admin||person.name===user.name||roles.fixed_admins?.includes(person.name))){
     pane.innerHTML='<div class="opsFormBody"><h4>Administrator · Protected</h4><p>Full access to all applications and future permissions. This assignment cannot be changed here.</p></div>';return;
    }
    const defaults=Object.fromEntries(Object.keys(catalog.permissions).map(k=>[k,false]));for(const k of ['view_schedule','submit_requests','cancel_appointments','call_contacts','text_contacts','navigate','change_own_password','submit_receipts'])defaults[k]=true;for(const k of ['create_appointments','edit_appointments','delete_appointments','update_status','review_requests','view_reports'])defaults[k]=!!person.can_create;defaults.see_requests=!!person.can_create&&!!person.see_requests;
    const individual={...(catalog.users.find(p=>p.name===person.name)?.grants||defaults)};for(const k of ['submit_receipts','view_schedule','show_vehicle_filter','show_search'])if(!(k in individual))individual[k]=true;
    const grants=role?.grants||individual;
    pane.innerHTML=formMarkup('officeEmployeeRole','Shared role',`<label>Role<select name="role_id"><option value="" ${!user.admin&&assigned?'disabled':''}>Individual permissions (existing)</option>${roles.roles.filter(r=>!r.builtin||user.admin).map(r=>`<option value="${r.id}" ${!user.admin&&r.id!==assigned&&Object.entries(r.grants).some(([k,v])=>v&&!roles.grantable.includes(k))?'disabled':''}>${esc(r.name)}</option>`).join('')}</select></label><p class="opsHint">Administrator grants full access across all applications. Changing administrator access signs this employee out. Individual permissions are kept when a role is assigned.</p>`,'Save role assignment')+`<div class="opsFormBody"><h4>Current access</h4><p>${esc(role?.name||'Individual permissions')} · ${Object.values(grants).filter(Boolean).length} enabled permissions</p>${role&&can('manage_roles')?'<button type="button" data-open-roles>Manage roles & permissions</button>':''}</div>`+formMarkup('officeEmployeeIndividual','Individual permissions',`<p class="opsHint">${role?'This employee uses a shared role. Change the role above to Individual permissions before editing individual access.':user.admin?'These settings apply only to this employee.':'An administrator can change individual permissions.'}</p><div class="officeEmployeeIndividualTools"><label>Find a permission<input type="search" data-individual-search placeholder="Search permissions"></label></div><div class="officePermissionGrid">${Object.entries(catalog.permissions).map(([k,label])=>`<label class="officePermissionRow"><span><strong>${esc(label)}</strong></span><input type="checkbox" name="grant_${k}" data-employee-grant="${k}" ${grants[k]?'checked':''} ${role||!user.admin?'disabled':''}></label>`).join('')}</div>`,'Save individual access');
    const roleForm=pane.querySelector('#officeEmployeeRole'),individualForm=pane.querySelector('#officeEmployeeIndividual');roleForm.elements.role_id.value=String(assigned||'');
    editor(roleForm,async()=>{
     otherEdits(roleForm);
     const choice=roleForm.elements.role_id.value?Number(roleForm.elements.role_id.value):null;
     const elevated=!!roles.roles.find(r=>r.id===choice)?.builtin;
     await api('admin/user-role',{name:person.name,role_id:choice});
     target.admin=elevated;
     setTimeout(()=>{if(current())choose(target);},0);
    },'Role assignment saved.');
    const individualEditor=editor(individualForm,async()=>{otherEdits(individualForm);const grants=Object.fromEntries([...individualForm.querySelectorAll('[data-employee-grant]')].map(e=>[e.dataset.employeeGrant,e.checked]));await api('admin/permissions',{name:person.name,grants,can_create:grants.create_appointments,see_requests:grants.see_requests});person.can_create=grants.create_appointments;person.see_requests=grants.see_requests;},'Individual permissions saved.');
    if(role||!user.admin)individualForm.querySelector('.opsSaveBar').hidden=true;
    individualForm.querySelector('[data-individual-search]').oninput=e=>{for(const row of individualForm.querySelectorAll('.officePermissionRow'))row.hidden=!row.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase());individualEditor.mark();};
    pane.querySelector('[data-open-roles]')?.addEventListener('click',()=>{if(clean())officeAction('roles');});
    }else if(key==='startup'){
     let data=await api('admin/ops-start?name='+encodeURIComponent(person.name));if(!current())return;
     pane.innerHTML=formMarkup('officeEmployeeStart','STORE OPS starting page',`<label>Default screen<select name="section"><option value="">Ask the employee to choose</option>${data.options.map(o=>`<option value="${esc(o.id)}">${esc(o.label)}</option>`).join('')}</select></label><label class="opsCheck"><input type="checkbox" name="allow_choice" ${data.allow_choice?'checked':''}> Allow this employee to choose their starting page</label><p class="opsHint">The default opens after sign-in. If employee choice is allowed, their selection is remembered for the server's current calendar day. Page availability comes from their role and existing permissions.</p>${data.section&&!data.options.some(o=>o.id===data.section)?'<p role="status">The previously selected page is no longer available to this employee. Choose an available page.</p>':''}`,'Save starting page');
     const form=pane.querySelector('form');form.elements.section.value=data.options.some(o=>o.id===data.section)?data.section:'';
     editor(form,async()=>{data=await api('admin/ops-start',{name:person.name,section:form.elements.section.value,allow_choice:form.elements.allow_choice.checked,revision:data.revision});},'STORE OPS starting page saved. Applies at the next sign-in.');
    }else if(key==='work'){
    const data=await api('workforce/assignment?name='+encodeURIComponent(person.name));if(!current())return;const a=data.assignment;
    pane.innerHTML=formMarkup('officeEmployeeWork','Work assignments',`${workJobAssignmentFields(data)}<fieldset><legend>Assigned work sites</legend>${data.sites.map(site=>`<label class="opsCheck"><input type="checkbox" name="site_${site.id}" data-employee-site="${site.id}" ${a.sites.includes(site.id)?'checked':''}> ${esc(site.name)}</label>`).join('')||'<p>No work sites have been configured.</p>'}</fieldset><label>Primary work site<select name="primary_site"><option value="">No primary site</option>${data.sites.map(site=>`<option value="${site.id}">${esc(site.name)}</option>`).join('')}</select></label><fieldset><legend>Schedule and time clock</legend>
    <label class="opsCheck"><input name="show_on_schedule" type="checkbox" ${a.show_on_schedule!==false?'checked':''}> Show on employee schedule</label>
    <p class="opsHint">Hiding an employee keeps their existing shifts, timecards and payroll history.</p>
    ${'skip_approval' in a?`<label class="opsCheck"><input name="skip_approval" type="checkbox" ${a.skip_approval?'checked':''}> Allow clock-in without a manager code</label>
    <p class="opsHint">Allows early and unscheduled clock-ins. Required location checks still apply.</p>`:''}<label class="opsCheck"><input name="require_location" type="checkbox" ${a.require_location?'checked':''}> Require location checks when clocking in and out</label></fieldset>
    ${'approval_manager' in a?`<label class="opsCheck"><input name="approval_manager" type="checkbox" ${a.approval_manager?'checked':''} ${a.approval_eligible?'':'disabled'}> Receive manager clock-in approval codes by text</label><p class="opsHint">${a.approval_eligible?'Texts go to the current profile mobile number. Re-enable after changing it.':'Requires a valid phone number and administrator, schedule management or time card approval access.'}</p>`:''}<p class="opsHint">Choose a primary job and site from the assignments above. Existing shifts, punches and timecards are preserved.</p><button type="button" data-employee-manage-jobs>Manage job choices</button>`,'Save assignments');
    const form=pane.querySelector('form');form.elements.primary_site.value=a.primary_site??'';const jobs=()=>workSelectedJobs(form);workJobAssignmentBind(form,data);
    form.querySelector('[data-employee-manage-jobs]').onclick=()=>{if(clean())officeAction('ops-jobs');};
    editor(form,async()=>{
      const changes={};
      for(const key of ['show_on_schedule','skip_approval','approval_manager']){
       const field=form.elements[key];
       if(field&&field.checked!==a[key])changes[key]=field.checked;
      }
      await api('workforce/assignment',{name:person.name,job_catalog:true,jobs:jobs(),primary_job:form.elements.primary_job.value,sites:[...form.querySelectorAll('[data-employee-site]:checked')].map(e=>Number(e.dataset.employeeSite)),primary_site:form.elements.primary_site.value?Number(form.elements.primary_site.value):null,require_location:form.elements.require_location.checked,...changes});
      Object.assign(a,changes);
    },'Work assignments saved.');
   }else if(key==='security'){
    pane.innerHTML=formMarkup('officeEmployeePassword','Reset password',field('password','New password or 4-digit passcode','','password','required minlength="4" maxlength="256" autocomplete="new-password"')+field('confirm','Confirm password','','password','required minlength="4" maxlength="256" autocomplete="new-password"')+'<p class="opsHint">Use 8–256 characters, or exactly four digits. The employee will need to sign in again.</p>','Save password')+formMarkup('officeEmployeePin','Staff PIN - Time Clock, DESK & STORE OPS',field('pin','New PIN (4 digits)','','password','required pattern="[0-9]{4}" minlength="4" maxlength="4" inputmode="numeric" autocomplete="new-password"')+'<p class="opsHint">The PIN is shared with Time Clock, DESK and STORE OPS. Existing PINs are never displayed.</p>','Save PIN')+'<div class="opsFormBody"><button type="button" data-clear-employee-pin>Clear existing PIN</button><p data-pin-status role="status"></p></div>';
    const password=pane.querySelector('#officeEmployeePassword'),pin=pane.querySelector('#officeEmployeePin');
    editor(password,async()=>{const result=await api('admin/password',{name:person.name,password:password.elements.password.value,confirm:password.elements.confirm.value});password.elements.password.value=password.elements.confirm.value='';if(result.signed_out){user=null;$('auth').hidden=false;$('posRoot').hidden=true;}},'Password changed. The employee must sign in again.');
    editor(pin,async()=>{await api('admin/clock-pin',{name:person.name,pin:pin.elements.pin.value});pin.elements.pin.value='';},'PIN saved.');
    pane.querySelector('[data-clear-employee-pin]').onclick=async e=>{if(!clean()||!confirm('Clear the staff PIN for '+person.name+'?'))return;const button=e.currentTarget;button.disabled=true;try{await api('admin/clock-pin',{name:person.name,pin:''});if(current())pane.querySelector('[data-pin-status]').textContent='PIN cleared.';}catch(error){if(current())pane.querySelector('[data-pin-status]').textContent=error.message;}finally{button.disabled=false;}};
   }else pane.innerHTML='<p class="opsFormBody">Your permissions do not allow changes to this account.</p>';
  }catch(error){if(current()){pane.innerHTML=`<p class="opsFormBody" role="alert">${esc(error.message)}</p><button type="button" data-retry-employee>Retry loading employee</button>`;pane.querySelector('[data-retry-employee]')?.addEventListener('click',()=>openPane(key));}}
  finally{if(current())loading=false;}
 }
 choose(directory.users.find(p=>p.name===officeEmployeeTarget)||directory.users.find(p=>!p.admin)||directory.users[0]);
}

async function officeRolesSettings(view,show,note,alive,editor,actions){
 let data=await api('roles');if(!alive())return;
 if(!data.can_edit)throw Error('Role management permission is required.');
 const root=view.root;root.classList.add('officeRolesSettings');
 show(`<div class="officeRoleWorkspace"><aside class="officeRoleDirectory"><div class="officeRoleDirectoryTitle"><h3>Roles</h3><button type="button" data-role-new>＋ New role</button></div><label for="officeRoleSearch">Find a role<input type="search" id="officeRoleSearch" placeholder="Search roles"></label><div data-role-list class="officeRoleList" aria-label="Saved roles"></div><button type="button" data-role-refresh>Refresh roles</button><p data-role-list-status role="status"></p></aside><form id="officeRoleForm">${actions.replace('Save changes','Add role')}<div class="opsFormBody"><div class="opsSectionHeading"><h3 data-role-heading>New role</h3><span data-role-total class="officeRoleTotal"></span></div><label for="officeRoleName">Role name<input id="officeRoleName" name="role_name" maxlength="80" required placeholder="For example: Dispatch driver"></label><p data-role-assigned class="opsIncluded"></p><fieldset class="officeOpsPageChoices"><legend>STORE OPS pages</legend><p class="opsHint">Choose the pages this role can open in STORE OPS. Action permissions below still apply. Dispatch also requires View schedule; paging requires a paging permission. Administrators retain all pages.</p><div class="officePermissionGrid" data-role-pages></div></fieldset><div class="officeRoleFilters"><label for="officePermissionSearch">Find a permission<input id="officePermissionSearch" type="search" placeholder="Search permissions"></label><label for="officePermissionGroup">Category<select id="officePermissionGroup"><option value="">All categories</option></select></label></div><div class="officeRoleBulk"><p data-role-shown role="status"></p><div class="opsButtons"><button type="button" data-role-enable>Enable shown</button><button type="button" data-role-disable>Disable shown</button><button type="button" data-role-clear>Clear filters</button></div></div><div data-role-permissions></div><p data-role-empty hidden>No permissions match your search.</p></div></form></div>`,note('Shared across applications','These roles control access in OFFICE, DESK and STORE OPS. They are global, regardless of the selected store.')+note('Changes apply to assigned users','Saving an existing role changes permissions for everyone assigned to it. Opening this page or changing filters does not change access.')+note('Assign a role','Use Staff → Users & permissions → Add users & assign roles, or the Access tab in an employee’s profile.')+note('Administrator access','Administrators retain full access. Other role managers can enable only permissions they already have. Locked permissions remain unchanged.'));
 const form=root.querySelector('#officeRoleForm'),name=form.elements.role_name,list=root.querySelector('[data-role-list]'),roleSearch=root.querySelector('#officeRoleSearch'),search=root.querySelector('#officePermissionSearch'),category=root.querySelector('#officePermissionGroup'),listStatus=root.querySelector('[data-role-list-status]');
 let selected=null,loading=false;
 const groups=Object.fromEntries(Object.entries(data.groups).filter(([,keys])=>keys.length));
 // Include any catalog entries not yet assigned to a server category.
 const grouped=new Set(Object.values(groups).flat()),other=Object.keys(data.permissions).filter(key=>!grouped.has(key));if(other.length)groups['Other permissions']=other;
 for(const title of Object.keys(groups))category.add(new Option(title,title));
 const assigned=id=>Object.values(data.assignments).filter(value=>value===id).length;
 function renderRoles(){
  const matches=data.roles.filter(role=>role.name.toLowerCase().includes(roleSearch.value.trim().toLowerCase()));
  list.innerHTML=matches.map(role=>`<button type="button" data-office-role="${role.id}" aria-pressed="${selected?.id===role.id}"><strong>${esc(role.name)}</strong><span>${assigned(role.id)} assigned · ${role.builtin?'Protected':Object.values(role.grants).filter(Boolean).length+' enabled'}</span></button>`).join('')||'<p>No matching roles. Select New role to add one.</p>';
  for(const button of list.querySelectorAll('button'))button.onclick=()=>{if(clean())choose(data.roles.find(role=>role.id===Number(button.dataset.officeRole)));};
 }
 function filter(){
  const query=search.value.trim().toLowerCase();let count=0,total=0,enabled=0,editable=0;
  for(const section of root.querySelectorAll('.officePermissionGroup')){
   let visible=0;
   for(const row of section.querySelectorAll('.officePermissionRow')){
    const control=row.querySelector('input'),match=(!category.value||category.value===section.dataset.group)&&(!query||row.textContent.toLowerCase().includes(query));
    row.hidden=!match;row.dataset.enabled=String(control.checked);row.querySelector('[data-permission-status]').textContent=control.checked?'Enabled':'Disabled';total++;if(control.checked)enabled++;if(match){visible++;count++;if(!control.disabled)editable++;}
   }
   section.hidden=!visible;
  }
  root.querySelector('[data-role-total]').textContent=enabled+' of '+total+' enabled';root.querySelector('[data-role-shown]').textContent=count+' of '+total+' permissions shown';root.querySelector('[data-role-empty]').hidden=!!count;
  root.querySelector('[data-role-enable]').disabled=root.querySelector('[data-role-disable]').disabled=!editable;
  if(!changedForms.has(form))listStatus.textContent='';
 }
 function choose(role=null){
  selected=role;listStatus.textContent='';name.value=role?.name||'';root.querySelector('[data-role-heading]').textContent=role?'Edit role':'New role';form.querySelector('[data-ops-save]').textContent=role?'Save role':'Add role';
  root.querySelector('[data-role-assigned]').textContent=role?`${assigned(role.id)} assigned user${assigned(role.id)===1?'':'s'}. Saving changes updates access for all assigned users.`:'Create a permission set, then assign it to employees. Existing accounts stay unchanged.';
  root.querySelector('[data-role-permissions]').innerHTML=Object.entries(groups).map(([title,keys])=>`<section class="officePermissionGroup" data-group="${esc(title)}"><h4>${esc(title)}</h4><div class="officePermissionGrid">${keys.map(key=>{const locked=!user.admin&&!data.grantable.includes(key);return `<label class="officePermissionRow"><span><strong>${esc(data.permissions[key])}</strong>${locked?'<small>Administrator-controlled</small>':''}</span><span class="officePermissionControl"><input type="checkbox" name="grant_${esc(key)}" data-office-grant="${esc(key)}" ${role?.grants[key]?'checked':''} ${locked?'disabled':''}><span data-permission-status></span></span></label>`;}).join('')}</div></section>`).join('');
  root.querySelector('[data-role-pages]').innerHTML=Object.entries(data.ops_pages).map(([key,label])=>{const locked=!user.admin&&!data.grantable_pages.includes(key);return `<label class="opsCheck"><input type="checkbox" name="ops_page_${esc(key)}" data-ops-page="${esc(key)}" ${(role?.ops_pages||data.grantable_pages).includes(key)?'checked':''} ${locked?'disabled':''}> ${esc(label)}${locked?' (administrator-controlled)':''}</label>`;}).join('');
  if(data.ops_pages.printorders && data.permissions.manage_print_orders){
   const note=document.createElement('small');
   note.textContent='Select Print Shop orders here and choose View Print Shop orders for read-only access or Manage Print Shop order board for full access. Clearing the page hides it for both permissions.';
   root.querySelector('[data-role-pages]').append(note);
  }
  name.disabled=!!role?.builtin;
  form.querySelector('.opsSaveBar').hidden=!!role?.builtin;
  if(role?.builtin){
   root.querySelector('[data-role-heading]').textContent='Administrator · Protected';
   root.querySelector('[data-role-assigned]').textContent=assigned(role.id)+' assigned · Full access to every application, including future permissions. Only an administrator can assign this role. It cannot be edited or deleted.';
   form.querySelectorAll('[data-office-grant],[data-ops-page]').forEach(input=>input.disabled=true);
  }
  filter();renderRoles();edit.reset();
 }
 const edit=editor(form,async()=>{
  if(selected?.builtin)throw Error('Administrator is a protected role.');
  const grants=Object.fromEntries([...form.querySelectorAll('[data-office-grant]')].map(input=>[input.dataset.officeGrant,input.checked]));
  const ops_pages=[...form.querySelectorAll('[data-ops-page]:checked')].map(e=>e.dataset.opsPage);
  const payload={name:name.value,grants,ops_pages,...(selected?{id:selected.id}:{})};
  const result=await api('roles',payload);if(!alive())return;
  const saved={id:result.id,name:payload.name.trim(),grants,ops_pages};data.roles=data.roles.filter(role=>role.id!==saved.id).concat(saved).sort((a,b)=>a.name.localeCompare(b.name));selected=saved;
  root.querySelector('[data-role-heading]').textContent='Edit role';form.querySelector('[data-ops-save]').textContent='Save role';name.value=saved.name;
  root.querySelector('[data-role-assigned]').textContent=`${assigned(saved.id)} assigned user${assigned(saved.id)===1?'':'s'}. Saving changes updates access for all assigned users.`;listStatus.textContent='';renderRoles();
 },'Role saved. Assigned users receive its updated permissions.');
 function clean(){if(loading||edit.isBusy())return false;if(changedForms.has(form)){listStatus.textContent='Save or discard your role changes first.';return false;}listStatus.textContent='';return true;}
 form.addEventListener('input',filter);form.addEventListener('change',filter);
 roleSearch.oninput=renderRoles;
 root.querySelector('[data-role-new]').onclick=()=>{if(clean()){choose();name.focus();}};
 root.querySelector('[data-role-clear]').onclick=()=>{search.value='';category.value='';filter();};
 for(const [action,value]of [['enable',true],['disable',false]])root.querySelector('[data-role-'+action+']').onclick=()=>{
  for(const row of root.querySelectorAll('.officePermissionRow')){const input=row.querySelector('input');if(!row.hidden&&!input.disabled)input.checked=value;}
  form.dispatchEvent(new Event('change',{bubbles:true}));
 };
 root.querySelector('[data-role-refresh]').onclick=async()=>{
  if(!clean())return;loading=true;const controls=[...root.querySelectorAll('input,select,textarea,button')].map(e=>[e,e.disabled]);controls.forEach(([e])=>e.disabled=true);listStatus.textContent='Refreshing roles…';
  try{const latest=await api('roles');if(!alive())return;if(!latest.can_edit)throw Error('Role management permission is required.');data=latest;controls.forEach(([e,disabled])=>e.disabled=disabled);choose(data.roles.find(role=>role.id===selected?.id));listStatus.textContent='Roles refreshed.';}
  catch(error){if(alive()){controls.forEach(([e,disabled])=>e.disabled=disabled);listStatus.textContent=error.message;}}
  finally{loading=false;}
 };
 choose(data.roles.find(r=>!r.builtin)||data.roles[0]||null);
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
// BEGIN APPOINTMENT SURVEY EDITOR
async function officeAppointmentSurveyEditor(root,alive,editor,actions){
 const data=await api('customer-surveys/settings');if(!alive())return;
 let settings=data.settings;
 const section=document.createElement('section');section.className='opsFormBody';section.id='officeAppointmentSurvey';
 section.innerHTML=`<h3>Appointment-linked customer survey</h3><p>Each completed appointment gets its own short link. Responses include the customer’s name, address, phone, email and assigned drivers above the completed survey, sent separately to <strong>${data.recipients.map(esc).join('</strong> and <strong>')}</strong>.</p><p class="opsHint">Publish the survey page before enabling links. Existing thank-you messages keep their wording while this is off. Enabling it applies to future thank-you texts only; it does not text old appointments.</p><form id="officeSurveySettings">${actions}<label class="dispatchMessageToggle"><input name="enabled" type="checkbox" ${settings.enabled?'checked':''}> Include a survey in thank-you texts</label><p class="opsHint">When enabled, the wording below replaces the regular Thank you message above. The automatic-send choice and once-per-appointment protection still apply.</p><label>Survey thank-you message<textarea name="message" rows="3" maxlength="1000" required>${esc(settings.message)}</textarea></label><p class="opsHint">Use {survey_link}, {customer}, and {type}. Brief store contact instructions are added automatically.</p><strong>Sample message</strong><p class="dispatchMessagePreview" data-survey-preview></p><p class="opsHint" data-survey-length></p><label>Link lifetime in days<input name="days" type="number" min="7" max="365" step="1" value="${settings.days}" required></label><p class="opsHint">Turning links off stops new invitations. Previously sent links remain available until they expire. One response is accepted per appointment.</p><p>${data.email_ready?'Outgoing email is configured.':'Configure the outgoing Gmail account before turning this on. Settings can be prepared while it is off.'}</p></form><h4>Survey email delivery</h4><div data-survey-mail></div><p data-survey-status role="status"></p>`;
 root.querySelector('.opsSettingsMain').append(section);
 const form=section.querySelector('form');
 const connection=data.email_connection;
 const connectionBox=document.createElement('div');connectionBox.className='opsIncluded opsSurveyEmailConnection';
 connectionBox.innerHTML=`<h4>Outgoing Gmail connection</h4><p>This sender is shared by reservation emails and survey responses. HR has its own connection. Verifying this connection does not send an email or turn reservation emails on.</p><p data-email-state role="status">${connection.ready?'Outgoing email is configured.':'An administrator must connect Gmail before survey links can be enabled.'}</p>`;
 section.insertBefore(connectionBox,form);
 if(data.can_connect_email){
  connectionBox.insertAdjacentHTML('beforeend',`<form id="officeSurveyEmailConnection">${actions}<label>Sending Gmail / Google Workspace address<input type="email" name="sender" autocomplete="email" value="${esc(connection.sender||'office@coastyfc.com')}" required></label><label>Sender name<input name="sender_name" maxlength="160" value="${esc(connection.sender_name||'Thrift Mart')}" required></label><label>Google app password<input name="app_password" type="password" autocomplete="new-password" spellcheck="false" maxlength="24" placeholder="${connection.ready?'Leave blank to keep the saved password':'16-letter Google app password'}"></label><p class="opsHint">Use a <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener noreferrer">Google app password</a>, not the normal account password. It is encrypted on the Operations server and never shown again.</p></form>`);
  const emailForm=connectionBox.querySelector('form');
  emailForm.querySelector('[data-ops-save]').textContent='Save & verify email';
  editor(emailForm,async()=>{const result=await api('customer-surveys/email-connection',{revision:connection.revision,settings_revision:connection.settings_revision,sender:emailForm.elements.sender.value,sender_name:emailForm.elements.sender_name.value,app_password:emailForm.elements.app_password.value},{signal:AbortSignal.timeout(65000)});Object.assign(connection,result);emailForm.elements.app_password.value='';data.email_ready=result.ready;connectionBox.querySelector('[data-email-state]').textContent='Gmail connection verified. No email was sent.';form.querySelector('[data-survey-email-ready]').textContent='Outgoing email is configured.';},'Gmail connection verified and saved. No email was sent.');
 }
 const readiness=document.createElement('p');readiness.dataset.surveyEmailReady='';readiness.textContent=data.email_ready?'Outgoing email is configured.':'Connect Gmail above before turning on survey links.';form.append(readiness);
 // Replace the static readiness paragraph with the live connection status.
 const oldReadiness=[...form.querySelectorAll('p')].find(p=>p!==readiness && (p.textContent==='Outgoing email is configured.' || p.textContent.startsWith('Configure the outgoing Gmail account')));if(oldReadiness)oldReadiness.remove();
 const preview=()=>{const message=form.elements.message.value.replaceAll('{customer}','Sample Customer').replaceAll('{type}','pickup').replaceAll('{survey_link}',data.sample_link)+' '+data.contact_note;section.querySelector('[data-survey-preview]').textContent=message;section.querySelector('[data-survey-length]').textContent=message.length+' characters before any Mobiz opt-out wording. Short links help, but the final wording and provider suffix determine how many SMS segments are used.';};
 form.addEventListener('input',preview);preview();
 editor(form,async()=>{const result=await api('customer-surveys/settings',{revision:settings.revision,enabled:form.elements.enabled.checked,message:form.elements.message.value,days:Number(form.elements.days.value)});settings=result.settings;},'Survey settings saved. No customer message was sent.');
 function deliveries(rows){
  const target=section.querySelector('[data-survey-mail]');target.replaceChildren();
  if(!rows.length){target.textContent='No survey responses received yet.';return;}
  for(const row of rows){const item=document.createElement('div');item.className='opsIncluded';const label=document.createElement('p');label.textContent=`${row.customer||'Customer'} · ${row.recipient} · ${row.status==='sent'?'Accepted by Gmail':row.status} · ${new Date(row.updated*1000).toLocaleString()}`;item.append(label);if(row.detail){const detail=document.createElement('p');detail.className='opsHint';detail.textContent=row.detail;item.append(detail);}if(['failed','uncertain'].includes(row.status)){const retry=document.createElement('button');retry.type='button';retry.textContent='Retry this email';retry.onclick=async()=>{if(!confirm('Check Gmail Sent first. Send this survey email again to '+row.recipient+'?'))return;retry.disabled=true;try{await api('customer-surveys/retry',{id:row.id,status:row.status,updated:row.updated,confirm:true});const latest=await api('customer-surveys/settings');if(alive())deliveries(latest.deliveries);}catch(error){if(alive()){section.querySelector('[data-survey-status]').textContent=error.message;retry.disabled=false;}}};item.append(retry);}target.append(item);}
 }
 deliveries(data.deliveries);
}

// END APPOINTMENT SURVEY EDITOR
