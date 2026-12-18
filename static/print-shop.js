(()=>{
 const $=s=>document.querySelector(s),main=$('main'),dlg=$('dialog'),panel=$('dialog section');
 const preview=new URLSearchParams(location.search).has('preview');
 const base=(location.hostname==='yfcprintshop.coastyfc.com'?'https://operations.coastyfc.com':'')+'/api/print-shop/',e=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const money=v=>v==null?'Request a quote':'$'+(v/100).toFixed(2);
 const one=(a,f)=>a.map(f).join('');
 let rows,index,version,cart=[],intent='Pickup',lastBody='',key;
 const palette={'White': 'ffffff', 'Black': '242429', 'Natural': 'eadbc5', 'Soft Cream': 'f6e8c5', 'Tan': 'cba980', 'Peach': 'efbfaa', 'Dust': 'bfaea4', 'Vintage Brown': '6e5143', 'Chestnut': '905343', 'Burnt Orange': 'c15b26', 'Yellow': 'fbd049', 'Military Green': '565834', 'Evergreen': '13543c', 'Bright Green': '40ba53', 'Sage': 'a5b19b', 'Navy': '262f4d', 'True Royal': '1756bd', 'Teal': '3bbac4', 'Team Purple': '69378b', 'Maroon': '722a3c', 'Charity Pink': 'ed6797', 'Red': 'bf3233', 'Storm': '9996a2', 'Asphalt': '4b4d52', 'Heather Gray': 'a6a6a6'};
 const sales=x=>['package','product','service'].includes(x.kind);
 const categories=x=>['category','collection'].includes(x.kind);
 const img=path=>`<img alt="" src="${base}${preview?'draft-':''}${path}">`;
 function picture(x,path=x.image){
  if(path)return `<div class="media">${img(path)}</div>`;
  const color=palette[x.color]?'#'+palette[x.color]:({'Black':'#191919','White':'#fff','Natural':'#ebddc1','Heather Gray':'#9a9996','Military Green':'#4a543d'})[x.color]||'#242427';
  const ink=/^#[0-9a-f]{6}$/i.test(color)&&[1,3,5].reduce((n,k,i)=>n+[.2126,.7152,.0722][i]*Math.pow(parseInt(color.slice(k,k+2),16)/255,2.2),0)>.179?'#171717':'#fff';
  const words=x.id==='custom-1'?['YOUR DESIGN','HERE']:({'yfc-1':['YFC','ORIGINAL'],'yfc-2':['GULF COAST','YFC'],'yfc-3':['COASTAL','EDITION'],'yfc-4':['EVERY STORY','MATTERS'],'yfc-5':['HOPE HAS A','NAME. JESUS.'],'yfc-6':['REACHING THE','NEXT GENERATION']})[x.id]||['YFC','PRINT SHOP'];
  return `<div class="media"><svg viewBox="0 0 400 400" aria-label="Concept tee" role="img"><ellipse cx="203" cy="359" rx="114" ry="9" opacity=".08"/>
   <path d="M151 44Q200 67 249 44L305 61 378 151 308 196 286 167 293 343 Q200 362 107 343L114 167 92 196 22 151 95 61Z" fill="${color}" stroke="#0002"/>
   <path d="M151 44 Q200 120 249 44Q200 65 151 44M98 64L114 167 94 193M302 64L286 167 308 193M108 342L135 218 124 337M292 342L268 218 276 337" fill="#0003"/>
   <path d="M149 48Q200 130 251 48 M108 335Q200 351 292 335 M30 143L98 188 M370 143L302 188" stroke="#8887" fill="none" stroke-width="2"/>
   <g fill="${ink}" text-anchor="middle" font-weight="900"><text x="200" y="153" font-size="${words[0].length<4?46:18}">${words[0]}</text><rect x="155" y="163" width="90" height="4" fill="#d62639"/><text x="200" y="188" font-size="14">${words[1]}</text></g></svg><small>Concept only</small></div>`;
 }
 function unitPrice(x,qty){
  let threshold=0,price=x.price;
  for(const tier of x.tiers||[])if(tier.qty<=qty&&tier.qty>threshold){threshold=tier.qty;price=tier.price}
  return price;
 }
 function render(){
  if(dlg.open)dlg.close();
  const key=location.hash.slice(1),x=index.get(key==='custom'?'custom-1':key);
  document.title=(x?.seo_title||x?.name||'Printing With a Purpose')+' | YFC Print Shop';
  $('meta[name=description]').content=x?.seo_description||x?.description||'Custom printing on the Mississippi Gulf Coast';
  if(x&&sales(x)){if(x.kind==='product'&&x.groups?.some(k=>['size','tee-size'].includes(k)))shirt(x);else detail(x);return}
  if(x?.kind==='page'){main.innerHTML=`<div class="wrap"><a href="#">← Home</a><h1>${e(x.name)}</h1>${x.image?img(x.image):''}<p class="copy">${e(x.description)}</p></div>`;return}
  const banners=rows.filter(i=>i.kind==='banner'),hero=banners[0],cats=rows.filter(categories);
  const group=x&&categories(x)?x:null;
  main.innerHTML=(!key&&hero?`<div class="hero"><div><small>Mississippi Gulf Coast · Youth for Christ</small><h1>${e(hero.name)}</h1><p>${e(hero.description)}</p><div class="line"><a class="cta" href="#${hero.target==='category-1'&&index.has('custom-1')?'custom':hero.target||'shop'}">Shop now →</a><button data-request="Quote">Start a custom quote ↗</button></div></div>${hero.image?img(hero.image):picture({...hero,color:"White"})}</div>`:'')+`<div class="wrap"><div class="bar"><h2>${e(group?.name||'Shop all')}</h2><label><input type="search" placeholder="Search products" aria-label="Search products"></label></div>
  <div class="chips"><a href="#shop" class="${group?'':'on'}">All</a>${one(cats,c=>`<a class="${group===c?'on':''}" href="#${c.id}">${e(c.name)}</a>`)}</div>
  ${group?`<p class="copy">${e(group.description)}</p>`:''}<div class="grid"></div>
  ${!key?one([...banners.slice(1),...cats.filter(c=>c.image||c.description)],a=>`<div class="feature">${a.image?img(a.image):''}<h2>${e(a.name)}</h2><p>${e(a.description)}</p><a class="secondary" href="#${a.target||a.id}">Explore →</a></div>`):''}</div>`;
  const filter=()=>{
   const term=$('[type=search]').value.toLowerCase();
   $('.grid').innerHTML=one(rows.filter(i=>sales(i)&&(!group||i.categories?.includes(group.id))&&(i.name+' '+(i.description||'')).toLowerCase().includes(term)),i=>`<a href="#${i.id}" class="tile">${picture(i)}<b>${e(i.name)}</b>${i.kind==='package'?i.quantity+' pieces · ':''}${money(i.price)}${i.kind==='service'?' per print':''}</a>`)||'<p>No matches. <button class="secondary" data-request="Quote">Ask about a custom order</button></p>';
  };$('[type=search]').oninput=filter;filter();
 }
 function shirt(x){
  const groups=x.groups.map(id=>index.get(id)).filter(Boolean);
  const size=groups.find(g=>['size','tee-size'].includes(g.id)),colors=groups.find(g=>g.id==='color');
  const placement=groups.find(g=>(g.id==='tee-placement'||g.id==='location')&&g.options?.length);
  const extras=groups.filter(g=>![size,colors,placement].includes(g)),files=[];
  if(!size?.options?.length){main.innerHTML='<div class="wrap">Size choices are unavailable. <a href="#shop">Shop all</a></div>';return}
  const swatches=colors?.options?.length?colors.options:[{label:x.color||'Standard'}];
  const sizeName=s=>s.startsWith('Youth ')?s.slice(6)+' (Youth)':s+' (Adult)';
  main.innerHTML=`<div class="teeBuilder"><a href="#shop">← Shop all</a><h1>${e(x.name)}</h1><p>${e(x.description)}</p>
   <details open><summary><div id="photo"></div><div><span>${e(index.get(x.categories?.[0])?.name||'T-Shirts')}</span><b>${e(x.name)}</b><span>${size.options.length} sizes</span><b id="price"></b></div></summary>
   <form id="builder"><fieldset><legend>What color?</legend><div id="colors">${one(swatches,(v,i)=>`<label title="${e(v.label)}"><input type="radio" value="${i}" name="tone" ${v.label===(swatches.find(o=>o.label===x.color)||swatches[0]).label?'checked':''}><span>${palette[v.label]?`<svg viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="4" fill="#${palette[v.label]}"/></svg>`:''}${e(v.label)}</span></label>`)}</div><p id="chosen"></p></fieldset>
   ${placement?`<fieldset><legend>Where should we print?</legend><div id="placement">${one(placement.options,(v,i)=>`<label><input type="radio" value="${i}" name="side" ${i?'':'checked'}>${e(v.label)}<span></span></label>`)}</div></fieldset>`:''}
   ${one(extras,g=>`<label>${e(g.name)}<select data-group="${g.id}" required>${one(g.options,v=>`<option value="${e(v.label)}">${e(v.label)}${v.extra?' +'+money(v.extra):''}</option>`)}</select></label>`)}
   <fieldset><legend>Sizes and quantities</legend>${one(x.tiers||[],t=>`<p>${t.qty}+ · ${money(t.price)} base price each</p>`)}<div id="rows"></div><button type="button" id="add">+ Add another size</button></fieldset>
   ${x.upload||placement?`<fieldset><legend>Upload your design</legend><p>PNG or JPG. Up to 5 files totaling 8 MB per order, up to 24 megapixels each.</p><input type="file" id="files" multiple accept="image/png,image/jpeg" hidden><button type="button" id="upload">Upload files</button><div id="fileList"></div></fieldset>`:''}
   <p role="alert" class="error"></p><div class="line"><button class="cta">Add to cart</button><b id="total">—</b></div>
   <p>Local pickup · Pay at the shop after staff review.</p></form></details></div>`;
  const form=$('#builder'),error=form.querySelector('.error');
  function sizeRow(){
   const row=document.createElement('div');row.className='size';
   row.innerHTML=`<b>—</b><label>Size<select required><option value="">Choose size</option>${one(size.options,v=>`<option value="${e(v.label)}">${e(sizeName(v.label))}</option>`)}</select></label><label>Qty<input type="number" required value="1" min="1" max="999"></label><button type="button" aria-label="Remove size">×</button>`;
   $('#rows').append(row);row.querySelector('button').onclick=()=>{row.remove();update()};update();return row;
  }
  let sample='';
  function update(){
   const tone=swatches[Number(form.elements.tone.value)],side=placement?.options[Number(form.elements.side?.value)];
   const choices={};if(colors)choices[colors.id]=tone.label;if(side)choices[placement.id]=side.label;
   for(const el of form.querySelectorAll('[data-group]'))choices[el.dataset.group]=el.value;
   const sizes=[...form.querySelectorAll('.size')].map(r=>({size:r.querySelector('select').value,qty:Number(r.querySelector('input').value)}));
   const item={id:x.id,choices,sizes,size_key:size.id,substitutions:[],qty:sizes.reduce((n,s)=>n+s.qty,0),art:[]};
   $('#chosen').textContent=tone.label;
   const image=x.mockups?.find(m=>m.label===tone.label)?.image||x.image;
   $('#photo').innerHTML=picture({...x,color:tone.label},image);
   if(sample&&!image){
    const old=$('#photo svg g');
    const design=document.createElementNS('http://www.w3.org/2000/svg','image');
    for(const [k,v] of Object.entries({x:140,y:113,width:120,height:115,href:sample}))design.setAttribute(k,v);
    old?.replaceWith(design)
   }
   const basePrice=unitPrice(x,item.qty+cart.filter(i=>i.id===x.id).reduce((s,i)=>s+i.qty,0));
   const from=option=>{
    if(basePrice==null)return 'Quote only';
    const opts={...choices};if(placement&&option)opts[placement.id]=option.label;
    const min=Math.min(...size.options.map(v=>v.extra||0));
    const extra=Object.entries(opts).reduce((s,[id,label])=>s+(index.get(id).options.find(v=>v.label===label)?.extra||0),0);
    return (size.options.some(v=>(v.extra||0)!==min)?'From ':'')+money(basePrice+extra+min);
   };
   $('#price').textContent=from(side);
   form.querySelectorAll('#placement span').forEach((s,i)=>s.textContent=from(placement.options[i]));
   recalculate([...cart.filter(i=>i.id===item.id).map(i=>JSON.parse(JSON.stringify({...i,art:[]}))),item]);
   form.querySelectorAll('.size').forEach((r,i)=>{r.querySelector('button').hidden=sizes.length===1;r.querySelector('b').textContent=sizes[i].size?money(basePrice==null?null:sizes[i].cents):'—'});
   $('#total').textContent=sizes.every(s=>s.size)?money(basePrice==null?null:item.cents):'—';
   $('#add').disabled=sizes.length>=Math.min(40,size.options.length);return item;
  }
  form.oninput=update;sizeRow();$('#add').onclick=()=>sizeRow().querySelector('select').focus();
  function displayFiles(){
   sample='';update();
   if(files.length){
    const reader=new FileReader(),first=files[0];
    reader.onload=()=>{if(files[0]===first&&form.isConnected){sample=reader.result;update()}};
    reader.readAsDataURL(first);
   }
   $('#fileList').innerHTML=one(files,(f,i)=>`<p>${e(f.name)} <button type="button" aria-label="Remove file" data-file="${i}">×</button></p>`);
   $('#fileList').querySelectorAll('button').forEach(b=>b.onclick=()=>{files.splice(Number(b.dataset.file),1);displayFiles()});
  }
  if($('#files')){
   $('#upload').onclick=()=>$('#files').click();
   $('#files').onchange=ev=>{
    const next=[...ev.target.files],all=[...files,...next],prior=cart.flatMap(i=>i.art);
    ev.target.value='';error.textContent='';
    if(all.length+prior.length>5||all.reduce((sum,f)=>sum+f.size,0)+prior.reduce((s,v)=>s+v.length*.75,0)>8388608||next.some(f=>!['image/png','image/jpeg'].includes(f.type))){error.textContent='Use up to five PNG or JPG files totaling 8 MB.';return}
    files.push(...next);displayFiles()
   };
  }
  form.onsubmit=async ev=>{
   ev.preventDefault();error.textContent='';
   if(cart.length>=10){error.textContent='Submit up to ten designs.';return}
   if(cart.flatMap(i=>i.art).length+files.length>5||cart.flatMap(i=>i.art).reduce((s,a)=>s+a.length*.75,0)+files.reduce((s,f)=>s+f.size,0)>8388608){error.textContent='Use up to five files totaling 8 MB per order.';return}
   if(x.upload&&!files.length){error.textContent='Please upload your design.';return}
   const item=update(),submit=form.querySelector('.cta');submit.disabled=true;
   try{
    for(const file of files)item.art.push(await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)}));
    cart.push(item);files.length=0;$('#rows').replaceChildren();sizeRow();if($('#fileList'))displayFiles();bag()
   }catch{error.textContent='Please check your artwork and try again.'}finally{submit.disabled=false}
  }
 }
 function detail(x){
  const groups=(x.groups||[]).map(k=>index.get(k)).filter(Boolean);
  main.innerHTML=`<div class="wrap"><a href="#shop">← Shop all</a><div class="detail"><div id="photo">${picture(x)}</div><div><small>YFC / ${e(x.kind)}</small><h1>${e(x.name)}</h1><p class="copy">${e(x.description)}</p><b>${money(x.price)}${x.kind==='service'?' per print':''}${x.minimum?' · '+money(x.minimum)+' minimum':''}</b>
  ${one(x.tiers||[],t=>`<p>${t.qty}+ · ${money(t.price)} each</p>`)}
  <form id="custom">${one(x.components||[],(c,i)=>`<p>${c.qty} × ${e(c.label)}</p>${c.substitution?`<label><input type="checkbox" value="${i}"> Substitute ${e(c.substitution)} (+${money(c.extra||0)})</label>`:''}`)}
  ${one(groups,g=>`<label>${e(g.name)}<select required data-choice="${g.id}">${one(g.options||[],v=>`<option value="${e(v.label)}" ${v.label===x.color?'selected':''}>${e(v.label)}${v.extra?' +'+money(v.extra):''}</option>`)}</select></label>`)}
  <label>${x.kind==='service'?'Prints':'Quantity'}<input type="number" min="1" max="999" required value="1" id="qty"></label>
  <label>Design (PNG or JPEG)${x.upload?' · required for pickup':''}<input id="art" type="file" accept="image/png,image/jpeg"></label>
  <p id="total"></p><button class="cta">${x.price==null?'Add for quote':'Add to cart'}</button><p role="alert"></p></form></div></div></div>`;
  const form=$('#custom');
  function update(){
   const qty=Number($('#qty').value),choices=Object.fromEntries([...form.querySelectorAll('select')].map(s=>[s.dataset.choice,s.value]));
   const substitutions=[...form.querySelectorAll(':checked')].filter(el=>el.type==='checkbox').map(v=>Number(v.value));
   let extra=0;
   for(const g of groups)extra+=g.options.find(o=>o.label===choices[g.id])?.extra||0;
   for(const i of substitutions)extra+=x.components[i].extra||0;
   const unit=unitPrice(x,qty+cart.filter(i=>i.id===x.id).reduce((s,i)=>s+i.qty,0));
   const cents=unit==null?0:(unit+extra)*qty;
   $('#total').textContent=unit==null?'Quote required':money(cents)+' before tax'+(x.minimum?' · minimum applied in cart':'');
   const mock=x.mockups?.find(m=>m.label===choices.color)||x.mockups?.find(m=>Object.values(choices).includes(m.label))||x.mockups?.find(m=>m.label===x.color);
   $('#photo').innerHTML=picture(x,mock?.image||x.image);
   return {id:x.id,qty,choices,substitutions,cents,art:[]}
  }
  form.oninput=update;update();
  form.onsubmit=async ev=>{
   ev.preventDefault();const item=update(),file=$('#art').files[0];
   if(cart.length>=10||(file&&cart.flatMap(i=>i.art).length>=5)||cart.flatMap(i=>i.art).reduce((sum,i)=>sum+i.length*.75,0)+(file?.size||0)>8388608){form.querySelector('[role=alert]').textContent='Use up to ten designs and five files totaling 8 MB.';return}
   if(file)item.art=[await new Promise(resolve=>{const r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.readAsDataURL(file)})];
   cart.push(item);if(x.price==null)intent='Quote';bag();
  }
 }
 function recalculate(basket=cart){
  for(const key of new Set(basket.map(i=>i.id))){
   const x=index.get(key),lines=basket.filter(i=>i.id===key);
   if(x.price==null)continue;
   const qty=lines.reduce((s,i)=>s+i.qty,0);
   const unit=unitPrice(x,qty);
   for(const i of lines){
    let extra=0;
    for(const [id,value] of Object.entries(i.choices))extra+=index.get(id).options.find(o=>o.label===value).extra||0;
    for(const n of i.substitutions)extra+=x.components[n].extra||0;
    if(i.sizes){
     i.cents=0;
     for(const row of i.sizes){
      const add=index.get(i.size_key).options.find(o=>o.label===row.size)?.extra||0;
      row.cents=(unit+extra+add)*row.qty;
      i.cents+=row.cents;
     }
    }else i.cents=(unit+extra)*i.qty;
   }
   const difference=Math.max(0,(x.minimum||0)-lines.reduce((s,i)=>s+i.cents,0));
   const last=lines[lines.length-1];last.cents+=difference;if(last.sizes)last.sizes[last.sizes.length-1].cents+=difference;
  }
 }
 function bag(){
  recalculate();
  $('#bag').textContent='Cart ('+cart.length+')';
  const pickup=cart.length&&cart.every(i=>index.get(i.id).price!=null&&(!index.get(i.id).upload||i.art.length));
  if(!pickup&&intent==='Pickup')intent='Quote';
  panel.innerHTML=`<h2>Your cart</h2>${one(cart,(v,i)=>`<div class="cartline"><strong>${v.qty} × ${e(index.get(v.id).name)}</strong><p>${e((v.sizes||[]).map(r=>r.qty+' × '+r.size).join(' · '))}</p><p>${e(Object.values(v.choices).join(' · '))} ${e(v.substitutions.map(n=>index.get(v.id).components[n].substitution).join(', '))}</p><div class="bar">${money(index.get(v.id).price==null?null:v.cents)} ${v.art.length?'Design attached':''}<button data-remove="${i}">Remove</button></div></div>`)}
  ${cart.length?`<h3>Priced subtotal · ${money(cart.reduce((v,i)=>v+i.cents,0))}</h3>Before tax · Pay at pickup`:'Start a custom project or add items from the shop.'}
  <form id="request"><label>Request type<select name="intent">${one(['Pickup','Quote','Price match'],t=>`<option ${t==='Pickup'&&!pickup?'disabled':''} ${intent===t?'selected':''}>${t}</option>`)}</select></label>
  ${!pickup&&cart.length?'<p>For pickup, choose priced items and add any required artwork.</p>':''}
  <label>Name<input name="name" required maxlength="100"></label><label>Phone<input type="tel" name="phone" required></label><label>Email<input type="email" name="email"></label>
  <label>Project details, size breakdown or competing price<textarea name="notes" maxlength="800"></textarea></label><button class="cta" ${preview?'disabled':''}>${preview?'Preview · sending disabled':'Send request'}</button><p class="error" role="alert"></p></form>`;
  if(!dlg.open)dlg.showModal();
  const form=$('#request');
  form.onsubmit=async event=>{
   event.preventDefault();if(preview)return;
   const payload={...Object.fromEntries(new FormData(form)),version,storefront:true,cart:cart.length?cart:[{qty:1,art:[]}]};
   const body=JSON.stringify(payload);
   if(lastBody!==body){key=Array.from(crypto.getRandomValues(new Uint8Array(18)),n=>n.toString(16).padStart(2,'0')).join('');lastBody=body}
   form.querySelector('button').disabled=true;
   try{
    const r=await fetch(base+'pickup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,key})});
    const result=await r.json();if(!r.ok)throw Error(result.error);
    cart=[];lastBody='';intent='Pickup';$('#bag').textContent='Cart (0)';
    panel.innerHTML=`<h2>Thank you!</h2><p>Request ${e(result.reference)} received. Our team will confirm the details before printing. No payment collected.</p>`
   }catch(err){form.querySelector('.error').textContent=err.message;form.querySelector('button').disabled=false}
  }
 }
 fetch(base+(preview?'draft':'store')).then(async r=>{
  const data=await r.json();if(!r.ok)throw Error(data.error);
  rows=data.records;version=data.version;index=new Map(rows.map(x=>[x.id,x]));
  if(preview)$('#notice').textContent='DRAFT PREVIEW · Proposed prices · Requests disabled';
  if(!rows.length){main.textContent='The catalog is not available yet.';return}
  $('#links').innerHTML=one(rows.filter(x=>x.kind==='page'),p=>`<a href="#${p.id}">${e(p.name)}</a>`);
  const custom=$('nav a[href="#custom"]');
  if(!index.has('custom-1')){if(index.has('category-1'))custom.href='#category-1';else custom.remove()}
  document.onclick=ev=>{const b=ev.target.closest('button');if(!b)return;
   if(b.dataset.request){intent=b.dataset.request;bag()}
   else if(b.id==='bag'){intent='Pickup';bag()}
   else if(b.dataset.remove!=null){cart.splice(Number(b.dataset.remove),1);bag()}
  };
  window.onhashchange=()=>{render();window.scrollTo(0,0)};render()
 }).catch(err=>main.textContent=err.message);
})();
