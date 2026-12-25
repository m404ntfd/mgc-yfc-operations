// OFFICE navigation changes only; existing editors, permissions and saves are reused.
const officeNavigationSections=[
 ['home','Home','⌂','Choose an area or search for a setting.'],
 ['products','Products','▦','Items, pricing, availability and donation intake.'],
 ['sales','Sales','＄','Transactions, refunds, cash drawers and pickup or delivery.'],
 ['store','Store setup','▣','Store identity, receipt branding and store tax rates.'],
 ['accounts','Customers','◎','Customer accounts, rewards and customer communications.'],
 ['giving','Giving','♥','Donors, received gifts, monthly giving and statements.'],
 ['accounting','Accounting','▤','Employee receipts, reimbursement requests and saved documents.'],
 ['staff','Staff','♙','Users, permissions, onboarding and timekeeping.'],
 ['reports','Reports','▥','Sales, store activity and labor reports.'],
 ['websites','Websites','◎','Traffic and form activity across the three public websites.'],
 ['ops-settings','Store Ops Settings','⚙','Shared Operations settings, dispatch setup, backups and server updates.'],
 ['system','System','⚙','Shared catalog rules, checkout settings, printers and installed versions.']
];
const officeStoreSections=new Set(['products','sales','store']);
const officeNavigationGroups=[
 {section:'websites',id:'website-reporting',title:'Website reporting',description:'Shared website reports, independent of the active retail store.',actions:['website-activity']},
 {section:'ops-settings',id:'ops-administration',title:'Administration',description:'These settings apply to the shared Operations server and all stores.',actions:['ops-page-colors','ops-mobile','ops-backups','ops-updates','ops-recent-changes','ops-jobs','ops-receipts']},
 {section:'ops-settings',id:'ops-dispatch',title:'Dispatch',description:'Pickup and delivery vehicles and customer notifications.',actions:['ops-vehicles','ops-notifications']},
 {section:'accounting',id:'receipts',title:'Receipts & Accounting',description:'Use the shared Operations receipt records and accounting tools.',actions:['receipt-all','receipt-accounting']},
 {section:"giving",id:"giving",title:"Donor management",description:"Keep ministry giving separate from store sales.",actions:["giving-workspace"]},
 {section:'products',id:'items',title:'Items & pricing',description:'Create products, manage prices and receive donated stock.',actions:['catalog','bundles','availability','bulk-catalog','thrift-intake']},
 {section:'products',id:'print-studio',title:'Print Shop website',description:'Manage the storefront, merchandise, packages and customer quotes.',actions:['print-studio']},
 {section:'system',id:'organization',title:'Shared product organization',description:'Revenue Centers → Departments → Sub Departments, shared across the catalog.',actions:['revenue-centers','departments','sub-departments']},
 {section:'system',id:'policies',title:'Shared payment rules',description:'Cash rounding, discount limits, surcharges and payment settings across stores.',actions:['cash-rules','discount-rules','surcharge-settings','card-future-settings']},
 {section:'store',id:'store-receipts',title:'Store & receipts',description:'Start with the active store. Store editors show the location being changed.',actions:['stores-profiles','receipt-design']},
 {section:'store',id:'store-taxes',title:'Store taxes',description:'Create tax rates with an explicit store assignment.',actions:['taxes']},
 {section:'sales',id:'transactions',title:'Transactions & cash',description:'Review sales, approve adjustments and manage cash drawers.',actions:['history','held','refunds','approvals','stores-drawers']},
 {section:'sales',id:'fulfillment',title:'Pickup & delivery',description:'Manage sold items awaiting collection or delivery.',actions:['thrift-pickups']},
 {section:'accounts',id:'accounts',title:'Customers & balances',description:'Customer profiles, store credit, vouchers and gift certificates.',actions:['thrift-customers','accounts','thrift-vouchers','stores-gifts','stores-members']},
 {section:'accounts',id:'programs',title:'Rewards & programs',description:'Color tags, donation prompts, loyalty and optional programs.',actions:['thrift-settings','stores-programs']},
 {section:'accounts',id:'messages',title:'Customer messages',description:'Shared reservation confirmations and reminders.',actions:['reservation-messages']},
 {section:'staff',id:'access',title:'Users & permissions',description:'One shared user directory with role-based access.',actions:['users','user-setup','roles','login-security']},
 {section:'staff',id:'hr',title:'Human resources',description:'Invite employees and review onboarding progress.',actions:['hr-onboarding']},
 {section:'staff',id:'timekeeping',title:'Timekeeping',description:'Manage time entries, schedules, requests and payroll.',actions:['timekeeping-manage','schedule-settings']},
 {section:'staff',id:'communications',title:'Communications oversight',description:'Review retained staff messages and attachments with permission.',actions:['review-communications']},
 {section:'reports',id:'sales',title:'Sales analysis',description:'Sales, tax, cash, products and transaction summaries.',actions:['report-center','reports','training-report']},
 {section:'reports',id:'customer-feedback',title:'Customer feedback',description:'Read completed pickup and delivery surveys and customer comments.',actions:['customer-surveys']},
 {section:'reports',id:'store',title:'Store activity',description:'Donations, color tags, pickups, vouchers and employee cash advances.',actions:['thrift-reports','cash-advance-report']},
 {section:'reports',id:'labor',title:'Labor & schedules',description:'Time-entry reports and printable employee schedules.',actions:['labor-reports','schedule-report']},
 {section:'system',id:'manuals',title:'Application manuals',description:'Read, download and email guides for the YFC suite.',actions:['suite-manuals']},
 {section:'system',id:'stores',title:'Appearance',description:'Choose your application color theme.',actions:['office-appearance']},
 {section:'system',id:'checkout',title:'Checkout & printing',description:'Terminals, DESK layouts, customer displays and ticket printing.',actions:['terminals','layouts','customer-display','printing-categories','printing']},
 {section:'system',id:'computers',title:'Computers & versions',description:'Computer registration, installed versions and the shared server.',actions:['computer-register','computer-updates','connection-settings','server']}
];
const officeNavigationAliases={'product-tools':'catalog',receipt:'stores-profiles',cards:'card-future-settings',server:'ops-updates'};
function officeSettingsPath(entry){
 const action=officeNavigationAliases[entry.action]||entry.action;
 const group=officeNavigationGroups.find(g=>g.actions.includes(action));
 const section=officeNavigationSections.find(s=>s[0]===(group?.section||entry.section));
 return [officeStoreSections.has(group?.section||entry.section)?'Store tools':'Global',section?.[1]||'Settings',group?.title].filter(Boolean).join(' › ');
}
function officeSyncStoreContext(pending=false){
 if(!officeMode||!$('officeActiveStore'))return;
 const store=retailStores.find(s=>s.id===retailStoreChoice);
 $('officeActiveStore').textContent=pending?'Connecting to selected store…':'Active store: '+(store?.name||posOverview?.settings.store||'Choose a store');
 $('officeStoreScope').setAttribute('aria-busy',String(pending));
 const picker=$('officeStoreChoice');if(picker){$('officeStorePicker').append(picker);picker.disabled=pending||!user;}
}
function officeMenuCards(){
 if(!user)return [];
 return [...officeAvailableCards().filter(c=>!officeNavigationAliases[c.action]),{action:'suite-manuals',title:'Application manuals',description:'Choose an app to read its guide, download a PDF or share by email.',section:'system',icon:'?',keywords:'help training guide manuals print shop orders desk store ops registration remote server customer display'},{action:'office-appearance',title:'Appearance & themes',description:'Choose your color theme or the store default.',section:'system',icon:'◐',keywords:'color colour liquid glass aero dark light gray grey'}];
}
if(officeMode){
 officeCards.push({section:'products',action:'print-studio',title:'Print Shop website',description:'Catalog, pictures, pricing, artwork, ZIP imports and quotes.',icon:'▤',permission:'manage_pos',keywords:'apparel shirts printing price match packages'});
 const opsCards=[
  ['mobile','Mobile experience','Mobile splash video and sign-in presentation.',['admin']],
  ['page-colors','Page colors','Header and background colors for Operations pages.',['admin']],
  ['backups','Backups','Shared server backups, archive and recovery settings.',['backup_settings','create_backups']],
  ['updates','Server updates','Check and coordinate updates to the Operations server.',['check_updates','configure_updates','install_updates']],
  ['recent-changes','Recent changes','Review the retained Operations audit log.',['view_audit']],
  ['jobs','Jobs','Create, edit and remove the job choices used for employee assignments and scheduling.',['manage_staff_schedule']],
  ['vehicles','Vehicles','Vehicles available for dispatch scheduling.',['manage_vehicles']],
  ['notifications','Dispatch notifications','Automatic on-our-way and thank-you text messages for pickups and deliveries.',['manage_dispatch_notifications']],
  ['receipts','Receipt categories','Categories used for submitted employee receipts.',['admin']]
 ].map(([key,title,description,grants])=>({action:'ops-'+key,title,description,grants,section:'ops-settings',icon:'⚙',keywords:'store ops operations global '+key}));
 const priorAvailable=officeAvailableCards;
 officeAvailableCards=function(){return [...priorAvailable(),...opsCards.filter(c=>user&&(user.admin||c.grants.some(can)))];};
 const priorAction=officeAction;officeAction=async function(action){
  const card=opsCards.find(c=>c.action===action)||(['roles','user-setup'].includes(action)?officeCards.find(c=>c.action===action):null);
  if(!navigationAllowed()||unfinished())return;
  officeOpsSettingsClose();
  if(!card)return priorAction(action);
  if(!officeAvailableCards().some(c=>c.action===action)){posMessage('Your role does not have access to this setting.');return;}
  $('officeTiles').hidden=true;$('officeWork').hidden=false;$('officeWorkTitle').textContent=card.title;
  for(const child of $('officeWork').children)if(!['officeWorkTitle','officeBack'].includes(child.id)&&!child.contains($('officeWorkTitle')))child.hidden=true;
  $('officeWork').classList.remove('officeReceiptTable');
  await officeOpsSettingsOpen(card);
 };
 new MutationObserver(()=>{if(!$('auth').hidden)officeOpsSettingsClose();}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 officeCards.push({section:'system',title:'Server connection',description:'Set the connection timeout shared by DESK, OFFICE and STORE OPS.',icon:'↔',action:'connection-settings',permission:'admin',keywords:'timeout connection seconds server retry network offline'});
 officeSections.splice(0,officeSections.length,...officeNavigationSections);
 const labels={
  catalog:['Products & item choices','Create items, set prices, and configure open prices, weights and add-ons.'],
  printing:['Printer routing','Assign printing categories to ticket destinations.'],
  'discount-rules':['Discount & return rules','Discount limits, eligible products and the return window.'],
  'card-future-settings':['Credit cards · future update','Credit cards and card surcharges will be added in future updates.'],
  users:['Add users & assign roles','Create shared accounts and assign their roles.'],
  'user-setup':['Employee profiles & access','Personal details, work assignments, PINs and individual access.'],
  reports:['Sales totals','Compare sales, tax, cash and store-credit totals.']
 };
 for(const card of officeCards){
  const group=officeNavigationGroups.find(g=>g.actions.includes(officeNavigationAliases[card.action]||card.action));
  if(group)card.section=group.section;
  if(labels[card.action])[card.title,card.description]=labels[card.action];
 }
 let officeGroup='',officeOpenedAction='';
 const navButtons=store=>officeSections.filter(s=>officeStoreSections.has(s[0])===store).map(([id,label,icon])=>`<button type="button" data-office-section="${id}"><span aria-hidden="true">${icon}</span>${label}</button>`).join('');
 officeNav.innerHTML=`<section id="officeStoreScope" class="officeNavScope" aria-labelledby="officeStoreScopeTitle"><h2 id="officeStoreScopeTitle">Store tools</h2><div class="officeScopeButtons">${navButtons(true)}</div><div class="officeScopeFooter"><label id="officeStorePicker" for="officeStoreChoice"><span>Working store</span></label><p id="officeActiveStore" role="status" aria-live="polite">Choose a store</p></div></section><section id="officeGlobalScope" class="officeNavScope" aria-labelledby="officeGlobalScopeTitle"><h2 id="officeGlobalScopeTitle">Global</h2><div class="officeScopeButtons">${navButtons(false)}</div><div class="officeScopeFooter" id="officeGlobalFooter"><p>Shared tools & reports<span>Use each report’s filters to choose its stores.</span></p></div></section>`;
 const navigation=document.createElement('div');navigation.id='officeNavigation';
 navigation.innerHTML='<nav id="officeBreadcrumb" aria-label="Settings location"></nav><nav id="officeGroups" aria-label="Settings groups"></nav><div id="officeGroupHeading"><h2></h2><p></p></div>';
 $('officeTiles').before(navigation);
 const availableGroups=cards=>officeNavigationGroups.filter(g=>cards.some(c=>g.actions.includes(c.action)));
 const tile=(card,attribute,extra='')=>`<button type="button" class="officeTile" ${attribute}><span class="officeIcon" aria-hidden="true">${esc(card.icon)}</span><span><strong>${esc(card.title)}</strong><small>${esc(card.description)}</small>${extra}</span><span aria-hidden="true">›</span></button>`;
 officeRender=function(){
  const cards=officeMenuCards(),groups=availableGroups(cards),sections=new Set(groups.map(g=>g.section));
  if(officeSection!=='home'&&!sections.has(officeSection)){officeSection='home';officeGroup='';}
  const section=officeSections.find(s=>s[0]===officeSection)||officeSections[0];
  const sectionGroups=groups.filter(g=>g.section===officeSection);
  if(!sectionGroups.some(g=>g.id===officeGroup))officeGroup=sectionGroups[0]?.id||'';
  const group=sectionGroups.find(g=>g.id===officeGroup);
  $('officeHeading').textContent=officeSection==='home'?'OFFICE settings':section[1];
  document.querySelector('.officeIntro p').textContent=section[3];
  for(const b of officeNav.querySelectorAll('[data-office-section]')){b.hidden=b.dataset.officeSection!=='home'&&!sections.has(b.dataset.officeSection);b.setAttribute('aria-current',b.dataset.officeSection===officeSection?'page':'false');}
  $('officeStoreScope').hidden=!user||![...sections].some(s=>officeStoreSections.has(s));
  $('officeGlobalScope').hidden=!user;
  officeSyncStoreContext();
  $('officeBreadcrumb').hidden=officeSection==='home';
  $('officeBreadcrumb').innerHTML='<button type="button" data-office-category="home">Home</button><span aria-hidden="true">›</span>'+`<button type="button" data-office-category="${section[0]}">${esc(section[1])}</button>`+(group?`<span aria-hidden="true">›</span><button type="button" data-office-group="${group.id}">${esc(group.title)}</button>`:'');
  const opened=cards.find(c=>c.action===officeOpenedAction);
  if(opened&&!$('officeWork').hidden)$('officeBreadcrumb').innerHTML+=`<span aria-hidden="true">›</span><strong aria-current="page">${esc(opened.title)}</strong>`;
  $('officeGroups').hidden=officeSection==='home'||!$('officeWork').hidden;
  $('officeGroups').innerHTML=sectionGroups.map(g=>`<button type="button" data-office-group="${g.id}" aria-pressed="${g.id===officeGroup}">${esc(g.title)}<span class="officeGroupCount">${cards.filter(c=>g.actions.includes(c.action)).length}</span></button>`).join('');
  $('officeGroupHeading').hidden=!group||!$('officeWork').hidden;
  $('officeGroupHeading').querySelector('h2').textContent=group?.title||'';
  $('officeGroupHeading').querySelector('p').textContent=group?.description||'';
  if(officeSection==='home'){
   $('officeTiles').innerHTML=[true,false].map(store=>{
    const list=officeSections.filter(s=>sections.has(s[0])&&officeStoreSections.has(s[0])===store);
    return list.length?`<h2 class="officeHomeScope">${store?'Store tools':'Global'}</h2>`+list.map(([id,title,icon,description])=>tile({title,icon,description},`data-office-category="${id}"`,`<span class="officeTileMeta">${groups.filter(g=>g.section===id).length} focused groups</span>`)).join(''):'';
   }).join('');
  }else{
   $('officeTiles').innerHTML=(group?.actions||[]).map(a=>cards.find(c=>c.action===a)).filter(Boolean).map(c=>tile(c,`data-office-action="${c.action}"`)).join('');
  }
  if(!$('officeTiles').innerHTML)$('officeTiles').innerHTML='<p>No settings are available for your role.</p>';
  $('officeBack').textContent='‹ Back to '+(group?.title||'settings');
 };
 officeHome=function(section='home',group=''){
  if(!navigationAllowed())return;
  if(unfinished()){posMessage('Save or discard your current work before changing settings.');return;}
  officeOpsSettingsClose();
  const legacy={hr:['staff','hr'],security:['staff','access'],timekeeping:['staff','timekeeping'],communications:['staff','communications']};
  [section,group]=legacy[section]||[section,group];
  officeSection=section;officeGroup=group;officeOpenedAction='';
  $('officeWork').hidden=true;$('officeTiles').hidden=false;officeRender();
 };
 const openExisting=officeAction;
 officeAction=async function(action){
  action=officeNavigationAliases[action]||action;
  const card=officeMenuCards().find(c=>c.action===action);
  if(!card){posMessage('Your role does not have access to this setting.');return;}
  if(!navigationAllowed())return;
  if(unfinished()){posMessage('Save or discard your current work before opening another setting.');return;}
  const group=officeNavigationGroups.find(g=>g.actions.includes(action));
  if(group){officeSection=group.section;officeGroup=group.id;}
  officeOpenedAction=action;officeRender();
  if(action==='suite-manuals')officeManuals();
  else if(action==='office-appearance')retailAppearanceButton.click();
  else if(action==='connection-settings')await officeConnectionSettings();
  else if(action==='print-studio')await openPrintStudio();
  else if(action==='website-activity')await officeWebsiteActivityOpen();
  else if(action==='customer-surveys')await officeSurveyResultsOpen();
  else await openExisting(action);
  officeRender();
 };
 $('officeTiles').onclick=e=>{const b=e.target.closest('button');if(b?.dataset.officeCategory)officeHome(b.dataset.officeCategory);else if(b?.dataset.officeAction)officeAction(b.dataset.officeAction);};
 navigation.onclick=e=>{const b=e.target.closest('button');if(b?.dataset.officeCategory)officeHome(b.dataset.officeCategory);else if(b?.dataset.officeGroup)officeHome(officeSection,b.dataset.officeGroup);};
 $('officeBack').onclick=()=>officeHome(officeSection,officeGroup);
 new MutationObserver(()=>{if($('auth').hidden)return;officeSection='home';officeGroup='';officeOpenedAction='';$('officeWork').hidden=true;$('officeTiles').hidden=false;officeRender();}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
}

async function officeConnectionSettings(){
 try{
  const settings=await api('connection-settings');
  const d=checkoutModal('Server connection',`<p>This setting applies to DESK, OFFICE and STORE OPS on all computers connected to this Operations server.</p><form id="officeConnectionSettings"><label>Connection timeout (seconds)<input name="timeout_seconds" type="number" min="1" max="120" step="1" required value="${settings.timeout_seconds}"></label><p>Default: <strong>10 seconds</strong>. Choose 1–120 whole seconds.</p><p>After the first successful login, each application saves this setting on its computer. Each time the application opens and connects, it checks for changes and updates its saved value. If the server is unavailable, it uses the last saved value.</p><button type="submit" class="primary">Save connection setting</button></form>`);
  d.classList.add('connectionSettingsDialog');
  const f=d.querySelector('form');let saving=false;
  f.onsubmit=async event=>{event.preventDefault();if(saving)return;saving=true;const button=f.querySelector('button');button.disabled=true;try{await api('connection-settings',{timeout_seconds:Number(f.elements.timeout_seconds.value),revision:settings.revision});changedForms.delete(f);checkoutClose(d);posMessage('Connection timeout saved. Applications refresh their saved setting when they connect.');}catch(error){checkoutError(d,error);}finally{saving=false;button.disabled=false;}};
 }catch(error){posMessage(error.message);}
}
