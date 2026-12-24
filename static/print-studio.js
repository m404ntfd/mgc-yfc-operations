async function openPrintStudio(){
 const dlg=document.createElement('dialog');dlg.id='printStudio';
 dlg.innerHTML=`<header><div><small>THE PRINT SHOP / OFFICE</small><h2>Website catalog</h2></div><span class="studioShortcuts"></span><button data-act="preview">Preview</button><button data-act="zip">ZIP tools</button><button data-act="publish" class="primary">Publish website</button><button data-act="close" aria-label="Close">✕</button></header><p role="status">Opening catalog…</p><div class="studioGrid"><nav></nav><section></section></div>`;
 document.body.append(dlg);dlg.showModal();
 const q=s=>dlg.querySelector(s),msg=text=>q('[role=status]').textContent=text,main=q('section'),nav=q('nav');
 const types={product:'Products',category:'Categories',collection:'Collections',package:'Packages',service:'Print services',modifier:'Modifier groups',banner:'Banners',page:'Website pages',requests:'Customer requests'};
 const money=n=>n==null?'Quote only':'$'+(n/100).toFixed(2);
 const number=n=>n===''?null:Math.round(Number(n)*100);
 const fmt=n=>n==null?'':(n/100).toFixed(2);
 let state,tab='product',pick='',dirty=false,active=null,busy=false,bundle=null,review=null;
 const ask=()=>!dirty||confirm('Discard unsaved changes?');
 const call=(op,data={})=>api('print-shop/studio',{op,revision:state?.revision,...data},{signal:AbortSignal.timeout(90000)});
 const show=html=>{main.innerHTML=html;main.scrollTop=0;dirty=false};
 const rows=()=>state.records.filter(x=>x.kind===tab).sort((a,b)=>a.sort_order-b.sort_order);
 const id=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(12)),n=>n.toString(16).padStart(2,'0')).join('');
 const button=(act,label,data='')=>`<button type="button" data-act="${act}" ${data}>${label}</button>`;
 const read64=f=>new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=reject;reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(f)});
 function* decodeParts(data){
  for(let i=0;i<data.length;i+=1048576){
   const str=atob(data.slice(i,i+1048576)),bytes=new Uint8Array(str.length);
   for(let n=0;n<str.length;n++)bytes[n]=str.charCodeAt(n);
   yield bytes;
  }
 }
 function shortcuts(){
  const link=(key,label,kind)=>state.records.some(x=>x.id===key&&x.kind===kind&&!x.archived)?button('quick',label,'data-key="'+key+'"'):'';
  q('.studioShortcuts').innerHTML=button('new-product','+ New product')+link('starter','Starter package','package')+link('custom-1','T-shirt pricing','product');
 }
 function tabs(){
  shortcuts();
  nav.innerHTML=Object.entries(types).map(([k,v])=>button('tab',v,`data-key="${k}" aria-pressed="${tab===k}"`)).join('');
 }
 function list(){
  tabs();msg(`${state.published} published records · Edits stay in draft until you publish.`);
  show(`<div class="studioHead"><h3>${types[tab]}</h3><input type="search" placeholder="Search by name or ID" aria-label="Search"><button data-act="add" class="primary">+ Add</button></div><div class="studioList"></div>`);
  const filter=()=>{
   const term=q('[type=search]').value.toLowerCase();
   q('.studioList').innerHTML=rows().filter(x=>(x.name+' '+x.id).toLowerCase().includes(term)).map(x=>`<article><div><strong>${esc(x.name)}</strong><small>${x.sort_order} · ${x.archived?'Archived':x.visible?'Included in next publish':'Hidden draft'}${['product','service','package'].includes(tab)?' · '+money(x.price):''}${x.verification_required||['package','service'].includes(tab)?state.verified.includes(x.id)?' · Verified':' · Verification needed':''}</small></div>${button('edit','Edit','data-key="'+x.id+'"')}${button('copy','Duplicate','data-key="'+x.id+'"')}${button('archive',x.archived?'Restore':'Archive','data-key="'+x.id+'"')}</article>`).join('')||'<p>No matching records.</p>';
  };q('[type=search]').oninput=filter;filter();
 }
 const grids={options:['label','extra'],components:['label','qty','substitution','extra'],tiers:['qty','price'],mockups:['label','image']};
 const captions={label:'Name',qty:'Quantity',extra:'Add $',price:'Unit $',substitution:'Substitute',image:'Color picture'};
 function row(k,x={}){
  return `<div class="studioRow">${grids[k].map(field=>field==='image'?upload('image',x.image):`<label>${field==='label'&&k==='mockups'?'Color option':captions[field]}<input data-cell="${field}" ${field==='substitution'?'':'required'} ${['qty','extra','price'].includes(field)?'type="number" min="'+(field==='qty'?1:0)+'" step="'+(field==='qty'?1:0.01)+'"':''} value="${esc(String(['price','extra'].includes(field)?fmt(x[field]??0):x[field]??''))}"></label>`).join('')}${button('remove','Remove')}</div>`;
 }
 function grid(k,label){return `<fieldset data-grid="${k}"><legend>${label}</legend>${(active[k]||[]).map(x=>row(k,x)).join('')}${button('row','+ Add row','data-key="'+k+'"')}</fieldset>`}
 function upload(k,path=''){
  return `<label>${k==='artwork'?'Private production artwork':'Website picture'}<input data-path="${esc(path)}" data-media="${k}" type="file" accept="${k==='image'?'image/jpeg,image/png,image/webp':'.pdf,.svg,.ai,.eps,.jpg,.jpeg,.png,.tif,.tiff,.psd'}">${path?`<small>${esc(path)}</small><span><input type="checkbox" data-clear> Clear file</span>`:''}</label>`;
 }
 function edit(x){
  active=x;pick=x.id;
  const sale=['product','package','service'].includes(tab);
  const field=(key,label,type='text')=>`<label>${label}<input name="${key}" ${['name','sort_order','quantity'].includes(key)?'required':''} ${type==='text'?'maxlength="120"':'type="number" min="0" step="'+(type==='cash'?'.01':'1')+'"'} value="${esc(String(type==='cash'?fmt(x[key]):x[key]??''))}"></label>`;
  const choices=(k,title,kinds)=>`<fieldset><legend>${title}</legend>${state.records.filter(a=>kinds.includes(a.kind)).map(a=>`<label class="studioChoice"><input type="checkbox" name="${k}" value="${a.id}" ${x[k]?.includes(a.id)?'checked':''}>${esc(a.name)}${a.archived?' (archived)':''}</label>`).join('')}</fieldset>`;
  msg(tab==='package'?'Enter the full package price. Garment quantities must add up to the total pieces.':sale?'Enter a base price and add quantity pricing rows for bulk discounts. Save before previewing.':'Editing draft · '+x.id);
  show(`<form class="studioForm"><div class="studioHead">${button('list','‹ Back')}<h3>${types[tab]}</h3>${sale&&!x.archived&&state.records.some(a=>a.id===x.id)?button('item-preview','Preview item','data-key="'+x.id+'"'):''}${state.records.some(a=>a.id===x.id)&&(x.verification_required||['package','service'].includes(tab))?button('verify',state.verified.includes(x.id)?'Verified':'Verify price & contents'):''}<button type="submit" class="primary">Save draft</button></div>
  <div class="studioRow">${field('name','Name')}${field('sort_order','Display order','int')}<label><span><input type="checkbox" name="visible" ${x.visible?'checked':''}> Include when publishing</span></label></div>
  <label>Description or page content<textarea name="description" rows="3" maxlength="3000">${esc(x.description||'')}</textarea></label>
  ${sale?`<div class="studioRow">${field('price',tab==='service'?'Per print $':'Price $ (blank for quote)','cash')}${field('minimum','Minimum per item across bag $','cash')}${field('color','Default color')}</div>
  ${tab==='package'?field('quantity','Total pieces','int')+grid('components','Package contents · charges per substitution per package'):''}
  ${grid('tiers','Quantity pricing · price per unit at or above quantity')}
  ${choices('categories','Categories & collections',['category','collection'])}${choices('groups','Required choices',['modifier'])}
  <label><span><input type="checkbox" name="upload" ${x.upload?'checked':''}> Require customer artwork for pickup</span></label>
  ${grid('mockups','Mockups · match a color option by name')}`:''}
  ${tab==='modifier'?grid('options','Choices · add-on per unit'):''}
  ${tab==='banner'?`<label>Link to<select name="target"><option value="">Shop all</option>${state.records.filter(a=>!['banner','modifier'].includes(a.kind)).map(a=>`<option value="${a.id}" ${a.id===x.target?'selected':''}>${esc(a.name)}</option>`).join('')}</select></label>`:''}
  ${tab!=='modifier'?`<div class="studioRow">${upload('image',x.image)}${sale?upload('artwork',x.artwork):''}</div>${field('seo_title','Search title')}${field('seo_description','Search description')}`:''}</form>`);
  if(x.artwork)q('form').insertAdjacentHTML('beforeend',button('download','Download private artwork'));
  q('form').onsubmit=e=>{e.preventDefault();run(save)};
 }
 async function media(el,files){
  if(el.files[0]){
   const f=el.files[0];if(f.size>8388608)throw Error('Choose a file up to 8 MB.');
   const path=(el.dataset.media==='image'?'images/':'artwork/')+id()+'-'+f.name.replace(/[^A-Za-z0-9._-]/g,'-').slice(-70);
   files.push({path,data:await read64(f)});return path;
  }
  return el.parentElement.querySelector('[data-clear]')?.checked?'':el.dataset.path;
 }
 async function save(){
  const f=q('form'),data=new FormData(f),x={...active},files=[];
  for(const k of ['name','description','color','seo_title','seo_description','target'])if(data.has(k))x[k]=data.get(k).trim();
  for(const k of ['visible','upload'])if(f.elements.namedItem(k))x[k]=data.has(k);
  for(const k of ['price','minimum'])if(data.has(k))x[k]=number(data.get(k))??(k==='minimum'?0:null);
  for(const k of ['sort_order','quantity'])if(data.has(k))x[k]=Number(data.get(k));
  for(const k of ['groups','categories'])if(f.elements.namedItem(k))x[k]=data.getAll(k);
  for(const el of f.querySelectorAll('[data-media]'))if(!el.closest('[data-grid]'))x[el.dataset.media]=await media(el,files);
  for(const box of f.querySelectorAll('[data-grid]')){
   const lines=x[box.dataset.grid]=[];
   for(const r of box.querySelectorAll('.studioRow')){
    const obj={};
    for(const el of r.querySelectorAll('[data-cell]')){
     const k=el.dataset.cell;obj[k]=k==='qty'?Number(el.value):['extra','price'].includes(k)?number(el.value):el.value.trim();
    }
    if(r.querySelector('[data-media]'))obj.image=await media(r.querySelector('[data-media]'),files);
    lines.push(obj);
   }
  }
  const records=state.records.slice(),i=records.findIndex(a=>a.id===x.id);
  records[i<0?records.length:i]=x;
  let included=0;
  if(x.visible&&!x.archived){
   const refs=new Set([...(x.groups||[]),...(x.categories||[])]);
   const deps=records.filter(r=>refs.has(r.id)&&!r.visible&&!r.archived);
   if(deps.length&&confirm('Also include the following dependencies in the next publication? '+deps.map(r=>r.name).join(', '))){
    for(const dep of deps)records[records.indexOf(dep)]={...dep,visible:true};
    included=deps.length;
   }
  }
  state=await call('save',{records,files});list();msg('Saved draft · '+x.name+(included?' · '+included+' linked records included':''));
 }
 function zip(){
  bundle=null;show(`<h3>Bulk catalog</h3><p>Use catalog.json and optional images/ and artwork/ folders. Up to 256 MB per ZIP and expanded catalog, 8 MB per file. Matching IDs require confirmation. Imported records start hidden.</p>${button('export','Export draft ZIP including private files')}<label>Choose ZIP<input type="file" accept=".zip"></label>${button('inspect','Validate & preview')}<div id="zipReview"></div>`);
 }
 async function requests(){
  tabs();const {requests}=await call('requests');
  msg('Website requests · production status stays on the Print Shop board.');
  show('<h3>Pickup, quotes & price matches</h3>'+requests.map(r=>{
   const c=JSON.parse(r.contact);
   return `<details><summary>W${r.id} · ${esc(r.intent)} · ${esc(c.name)} · ${esc(r.status)}</summary><p>${esc(c.phone)} · ${esc(c.notes)}</p>${JSON.parse(r.items).map(i=>`<p>${i.quantity} × ${esc(i.name)} · ${i.quote_only?'Quote needed':money(i.cents)}</p>`).join('')}<select>${['New','Reviewing','Quoted','Accepted','Declined','Archived'].map(v=>`<option ${v===r.status?'selected':''}>${v}</option>`).join('')}</select><label>Internal notes / proposed quote<textarea>${esc(r.note)}</textarea></label>${button('review','Save review',`data-key="${r.id}" data-rev="${r.revision}"`)}</details>`;
  }).join('')+(requests.length?'':'<p>No requests yet.</p>'));
 }
 async function run(fn){
  if(busy)return;busy=true;main.inert=true;
  try{await fn()}catch(e){msg(e.message||'Unable to complete that action.')}finally{busy=false;main.inert=false}
 }
 dlg.oninput=e=>{if(e.target.closest('form,details'))dirty=true;if(e.target.type==='file'&&bundle)zipReset()};
 function zipReset(){bundle=null;q('#zipReview').replaceChildren()}
 dlg.oncancel=e=>{if(busy||!ask())e.preventDefault()};
 dlg.onclose=()=>{watch.disconnect();dlg.remove()};
 const watch=new MutationObserver(()=>{if(!user||!$('auth').hidden)dlg.close()});
 watch.observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 dlg.onclick=e=>{
  const b=e.target.closest('[data-act]');if(!b)return;
  run(async()=>{
   const {act,key}=b.dataset;
   if(act==='row'){b.insertAdjacentHTML('beforebegin',row(key));dirty=true;return}
   if(act==='remove'){b.closest('.studioRow').remove();dirty=true;return}
   if(act==='review'){
    const box=b.closest('details');await call('review',{id:Number(key),revision:Number(b.dataset.rev),status:box.querySelector('select').value,note:box.querySelector('textarea').value});await requests();return
   }
   if(dirty&&['preview','item-preview','publish','verify'].includes(act))throw Error('Save the draft before continuing.');
   if(!ask())return;
   if(act==='new-product'){tab='product';tabs();edit({kind:tab,id:id(),name:'',sort_order:state.records.length,visible:false,archived:false});return}
   if(act==='quick'){const record=state.records.find(x=>x.id===key);tab=record.kind;tabs();edit(record);return}
   if(act==='item-preview'){
    show(button('quick','Back to editor','data-key="'+key+'"')+'<iframe title="Draft item" src="/print-shop?preview=1#'+encodeURIComponent(key)+'"></iframe>');
    msg('Customer view of saved draft / Requests disabled');return
   }
   if(act==='close'){dlg.close();return}
   if(act==='tab'||act==='list'){tab=key||tab;if(tab==='requests')await requests();else list();return}
   if(act==='preview'){show('<iframe title="Draft shop" src="/print-shop?preview=1"></iframe>');msg('Draft preview · includes hidden items · checkout disabled');return}
   if(act==='publish'){
    const count=state.records.filter(a=>a.visible&&!a.archived).length;
    if(confirm('Replace the website catalog with '+count+' included records?')){state=await call('publish',{confirm:true});list();msg('Website catalog published.')}return
   }
   if(act==='verify'){if(confirm('I verified the saved price, charges and quantities for '+active.name+' ('+money(active.price)+').')){state=await call('verify',{id:pick});edit(active)}return}
   if(act==='zip'){zip();return}
   if(act==='export'||act==='download'){
    const result=act==='download'?await call('artwork',{id:pick}):await call('export'),a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([...decodeParts(result.zip||result.data)],{type:result.zip?'application/zip':'application/octet-stream'}));a.download=result.filename||'Print-Shop-PRIVATE.zip';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);return
   }
   if(act==='inspect'){
    zipReset();const f=q('[type=file]').files[0];if(!f?.size||f.size>256*1024*1024)throw Error('Choose a ZIP up to 256 MB.');
    let upload,offset=0;
    while(offset<f.size){
     if(!dlg.open)throw Error('Upload closed.');
     msg('Uploading ZIP '+Math.floor(offset*100/f.size)+'%');
     const end=Math.min(offset+3*1024*1024,f.size);
     const part=await call('chunk',{upload,offset,size:f.size,data:await read64(f.slice(offset,end))});
     if(!part.upload||part.offset!==end)throw Error('Upload interrupted. Validate and preview again.');
     upload=part.upload;offset=end;
    }
    msg('Validating ZIP…');
    review=await call('preview',{upload});bundle=upload;
    q('#zipReview').innerHTML=`<h3>${review.added.length} new · ${review.matching.length} matching · ${review.files} files</h3>${review.records.map(a=>`<p>${review.matching.includes(a.id)?'Replace':'Add'} · ${esc(a.name)} · ${a.kind} · ${a.id} ${a.price!=null?money(a.price):''}</p>`).join('')}${review.matching.length?'<label><input type="checkbox"> Replace matching drafts</label>':''}${button('import','Import as hidden drafts')}`;msg('Validated. No records changed.');return
   }
   if(act==='import'){state=await call('import',{upload:bundle,token:review.token,replace:!!q('#zipReview input')?.checked});bundle=null;tab='product';list();msg('Imported hidden drafts. Published items are unchanged.');return}
   const x=state.records.find(a=>a.id===key);
   if(act==='edit')edit(x);
   if(act==='add'||act==='copy')edit({...x,name:x?x.name+' copy':'',kind:tab,id:id(),sort_order:state.records.length,visible:false,archived:false});
   if(act==='archive'){if(!x.archived&&!confirm('Archive '+x.name+'? The published copy stays until you publish again.'))return;state=await call('save',{records:state.records.map(a=>a===x?{...a,archived:!a.archived,visible:false}:a)});list()}
  })
 };
 await run(async()=>{state=await call('read');list()});
}
