(()=>{
 const app=location.pathname.split('/')[1],root='/'+app+'/';
 const office=app==='office',desk=app==='pos',orders=app==='print-order-manager';
 const find=selector=>document.querySelector(selector);
 const small=matchMedia('(max-width:900px)');
 const installed=matchMedia('(display-mode: standalone)');
 let installPrompt;
 window.addEventListener('beforeinstallprompt',event=>{
  if(!small.matches)return;
  event.preventDefault();installPrompt=event;
 });
 function start(){
  if(!small.matches||find('#mobileAppDock')||window.pywebview?.api)return;
  if('serviceWorker' in navigator&&window.isSecureContext)
   navigator.serviceWorker.register(root+'mobile-worker.js',{scope:root}).catch(()=>{});
  const dock=document.createElement('nav');
  dock.id='mobileAppDock';dock.setAttribute('aria-label','Quick navigation');
  const auth=find(orders?'#pm-login form':'#auth');
  const workspace=find(orders?'#printBoard':'#posRoot');
  if(!auth||!workspace)return;
  const install=document.createElement('button');
  install.type='button';install.className='mobileInstall';install.textContent='Add to Home Screen';
  const help=document.createElement('dialog');
  help.id='mobileInstallHelp';
  help.innerHTML='<img width="58" height="58" alt="" src="'+root+'icon-180.png"><h2>Install '+(orders?'Print Shop Order Manager':office?'OFFICE':'DESK')+'</h2><p>On iPhone or iPad, open this page in Safari. Tap Share, then Add to Home Screen and Add.</p><p>On Android, open the browser menu and choose Install app or Add to Home screen.</p><p>Connect to Operations to sign in and work.</p><form method="dialog"><button>Done</button></form>';
  install.onclick=async()=>{
   if(!installPrompt){help.showModal();return;}
   const prompt=installPrompt;installPrompt=null;
   try{await prompt.prompt();}catch{help.showModal();}
  };
  if(!installed.matches&&!navigator.standalone)auth.append(install);
  window.addEventListener('appinstalled',()=>install.remove());
  document.body.append(help,dock);
  function jump(selector){
   const target=find(selector);
   if(target)target.scrollIntoView({block:'start'});
  }
  const symbols={
   Menu:'M3 5h18M3 12h18M3 19h18',Home:'M3 10l9-7 9 7v11h-7v-7h-4v7H3Z',
   Workspace:'M3 4h18v16H3ZM3 9h18M9 9v11',Account:'M5 21a7 7 0 0 1 14 0M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
   Checkout:'M2 4h3l3 12h11l3-9H6M10 20h1m6 0h1',Products:'M3 6l9-4 9 4v12l-9 4-9-4ZM3 6l9 5 9-5M12 11v11',Transactions:'M3 7h17l-4-4M21 17H4l4 4',More:'M3 6h18M3 12h18M3 18h18',
   Register:'M4 3h16v12H4ZM2 20h20M12 15v5',Items:'M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 14h7v7h-7Z',
   Receipt:'M5 3h14v18l-4-2-3 2-3-2-4 2ZM9 8h6M9 13h4',Payments:'M2 5h20v14H2ZM2 10h20M6 15h4',
   Board:'M3 4h18v16H3ZM9 4v16M15 4v16',New:'M3 5h18v14H3ZM3 12h5l2 3h4l2-3h5',
   Printing:'M6 8V3h12v5M6 17H2V8h20v9h-4M6 14h12v7H6Z',Ready:'M3 12l6 6L21 5'
  };
  function shortcut(label,action){
   const button=document.createElement('button');
   button.type='button';button.onclick=action;
   button.innerHTML='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+symbols[label]+'"/></svg>';
   button.append(label);dock.append(button);
   return button;
  }
  const top=()=>window.scrollTo(0,0);
  function phoneRegister(){
   const page=document.createElement('section');
   page.id='phoneSale';
   page.innerHTML=`<div class="saleSearch"><label><svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><circle cx="10" cy="10" r="7"/><path d="M15 15L22 22"/></svg><input type="search" aria-label="Search products" placeholder="Search" autocomplete="off"></label><button type="button" data-bag aria-label="View cart"><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 7h16l1 14H3L4 7Zm5 2V5a3 3 0 0 1 6 0v4"/></svg></button></div>
    <div class="saleTabs"><button data-tab="pad">Keypad</button><button data-tab="groups">Categories</button><button data-tab="products">All products</button></div>
    <div class="salePath" hidden><button aria-label="Back to categories">&#8592;</button><span></span></div>
    <div class="salePad"><div class="phoneAmount"><output>$0.00</output><button data-undo aria-label="Backspace">&#9003;</button></div>
    <select aria-label="Open-price item"></select>
    <div class="phoneDigits"></div></div><div class="phoneTiles" hidden></div>
    <div class="phoneNotice" role="status" hidden></div>
    <button class="phoneCart">View Cart</button>`;
   find('.registerLayout').before(page);
   const el=s=>page.querySelector(s),search=el('input'),price=el('select'),tiles=el('.phoneTiles'),notice=el('.phoneNotice');
   let tab='pad',group=null,digits='',oldCart='',oldCount=0,noticeTimer,initial=true;
   const makeButton=(label,action)=>{
    const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=action;return b;
   };
   function view(mode){
    document.body.dataset.phoneDesk=mode;
    page.hidden=!small.matches||mode!=='sale';back.hidden=!small.matches||mode==='sale';
    for(const button of dock.children)button.setAttribute('aria-pressed',String(button.dataset.page===mode));
    top();
   }
   const checkout=shortcut('Checkout',()=>{choose('pad');});
   checkout.dataset.page='sale';
   const catalog=shortcut('Products',()=>choose('products'));
   shortcut('Transactions',()=>find('#posSalesShortcut').click());
   shortcut('More',()=>view('more')).dataset.page='more';
   function cart(){view('cart');}
   el('[data-bag]').onclick=el('.phoneCart').onclick=cart;
   const back=makeButton('←  Checkout',()=>view('sale'));back.className='phoneBack';find('#posPanel').prepend(back);
   function amount(){
    el('output').textContent=posMoney(Number(digits));
    el('[data-undo]').disabled=!digits;
    el('[data-plus]').disabled=!Number(digits)||!price.value;
   }
   function key(k){
    if(k==='C')digits='';
    else if(k==='back')digits=digits.slice(0,-1);
    else if(digits.length<9)digits=(digits+k).replace(/^0+/,'');
    amount();
   }
   for(const k of '123456789C0')el('.phoneDigits').append(makeButton(k,()=>key(k)));
   const plus=makeButton('+',()=>{
    if(!price.value||!Number(digits))return;
    flowAddProduct(price.value,Number(digits));
   });
   plus.dataset.plus='';plus.setAttribute('aria-label','Review price and add item');el('.phoneDigits').append(plus);
   el('[data-undo]').onclick=()=>key('back');price.onchange=amount;
   function choose(next,category=null){
    tab=next;group=category;search.value='';view('sale');draw();
   }
   for(const button of page.querySelectorAll('[data-tab]'))button.onclick=()=>choose(button.dataset.tab);
   el('.salePath button').onclick=()=>choose('groups');
   search.oninput=()=>{group=null;tab='products';draw();};
   function tile(title,subtitle,action,image){
    const b=makeButton('',action),name=document.createElement('strong'),detail=document.createElement('small');
    name.textContent=title;detail.textContent=subtitle;
    if(image&&/^data:image\/(jpeg|png|webp);base64,/.test(image)){
     const img=document.createElement('img');img.alt='';img.src=image;b.append(img);
    }
    b.append(name,detail);tiles.append(b);return b;
   }
   function draw(){
    if(!small.matches||!posOverview)return;
    const products=posOverview.products,groups=retailLayout?.groups;
    const allowed=groups?new Set(groups.flatMap(g=>g.products)):null;
    const list=products.filter(p=>!allowed||allowed.has(p.id));
    const variable=list.filter(p=>p.rules?.open_priced&&!p.rules.sold_by_weight&&p.available!==false);
    if(initial&&products.length){initial=false;if(!variable.length)tab='products';}
    const selected=price.value;
    price.replaceChildren(new Option(variable.length?'Choose an open-price item':'No open-price items configured',''),...variable.map(p=>new Option(p.name,p.id)));
    if(variable.some(p=>p.id===selected))price.value=selected;
    else if(variable.length===1)price.value=variable[0].id;
    price.disabled=!variable.length;
    amount();
    if(document.body.dataset.phoneDesk==='sale'){
     checkout.setAttribute('aria-pressed',String(tab==='pad'));
     catalog.setAttribute('aria-pressed',String(tab!=='pad'));
    }
    el('.salePad').hidden=tab!=='pad';tiles.hidden=tab==='pad';
    el('.saleTabs').hidden=!!group;el('.salePath').hidden=!group;
    el('.salePath span').textContent=group?.name||'';
    for(const b of page.querySelectorAll('[data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===tab));
    tiles.replaceChildren();
    if(tab==='groups'){
     const categories=groups||[...new Set(list.map(p=>p.category))].map(category=>({
      name:list.find(p=>p.category===category)?.reporting?.sub_department||category||'Other',
      products:list.filter(p=>p.category===category).map(p=>p.id)
     }));
     for(const g of categories)tile(g.name,g.products.length+' items',()=>choose('products',g));
     const shirts=find('#posCategories button:not([data-category]):not([data-screen])');
     if(shirts)tile('Print Shop','Shirts & orders',()=>shirts.click());
    }else if(tab==='products'){
     const q=search.value.trim().toLowerCase();
     for(const p of list){
      if(group&&!group.products.includes(p.id))continue;
      if(q&&![p.name,p.category,p.reporting?.sub_department,p.sku,p.barcode].some(v=>String(v||'').toLowerCase().includes(q)))continue;
      const b=tile(p.name,p.available===false?'Unavailable':p.rules?.open_priced?'Variable':posMoney(p.display_price??p.price)+(p.rules?.sold_by_weight?' / lb':''),()=>flowAddProduct(p.id),p.rules?.shirt?.image);
      b.disabled=p.available===false;
     }
    }
    if(!tiles.children.length)tiles.textContent=search.value?'No matching items.':'No products available.';
    const count=posCurrent?.lines.reduce((n,l)=>n+l.quantity,0)||0,id=posCurrent?.id||'';
    if(oldCart===id&&count>oldCount&&oldCart&&document.body.dataset.phoneDesk==='sale'){
     digits='';amount();notice.textContent='✓  Added to Cart';notice.hidden=false;
     clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>notice.hidden=true,1800);
    }
    oldCart=id;oldCount=count;
    if(posPending&&document.body.dataset.phoneDesk==='sale')view('cart');
    el('.phoneCart').textContent=count?'View Cart  ('+count+')  ·  '+posMoney(posCurrent.total):'View Cart';
   }
   new MutationObserver(draw).observe(find('#posCatalog'),{childList:true});
   new MutationObserver(()=>{if(!find('#posReceipt').hidden&&small.matches)view('cart');}).observe(find('#posReceipt'),{attributes:true,attributeFilter:['hidden']});
   new MutationObserver(()=>{if(workspace.hidden){digits='';search.value='';group=null;initial=true;oldCart='';tab='pad';view('sale');}}).observe(workspace,{attributes:true,attributeFilter:['hidden']});
   small.addEventListener('change',()=>{page.hidden=!small.matches||document.body.dataset.phoneDesk!=='sale';back.hidden=!small.matches||document.body.dataset.phoneDesk==='sale';if(small.matches)draw();});
   view('sale');draw();
  }
  if(office){
   const store=document.createElement('small');
   store.className='mobileStore';
   find('.sidebar .brand').append(store);
   const updateStore=()=>{
    const active=find('#officeActiveStore');
    store.textContent=active&&!active.closest('[hidden]')?active.textContent:'';
   };
   const watchStore=new MutationObserver(updateStore);
   watchStore.observe(find('#officeNav'),{childList:true,subtree:true,attributes:true,attributeFilter:['hidden']});
   updateStore();
   const menu=shortcut('Menu',()=>{expand(!document.body.classList.contains('mobileMenuOpen'));top();});
   menu.setAttribute('aria-controls','officeNav');
   function expand(value){
    document.body.classList.toggle('mobileMenuOpen',value);
    menu.setAttribute('aria-expanded',String(value));
   }
   expand(false);
   shortcut('Home',()=>find('#officeNav [data-office-section="home"]')?.click());
   shortcut('Workspace',()=>{expand(false);jump('#posRoot');});
   shortcut('Account',()=>{expand(false);top();});
   document.addEventListener('click',event=>{
    if(event.target.closest('#officeNav [data-office-section],#officeTiles .officeTile')){
     expand(false);
     if(small.matches)requestAnimationFrame(()=>jump('#posRoot'));
    }
   });
  }else if(desk){
   phoneRegister();
  }else{
   shortcut('Board',top);
   for(const [index,name] of ['New','Printing','Ready'].entries()){
    shortcut(name,()=>jump('#printBoard .pb-lane[data-stage="'+index+'"]'));
   }
  }
  function refresh(){
   const visible=!workspace.hidden&&find(orders?'#pm-login':'#auth').hidden;
   dock.hidden=!visible;
   document.body.classList.toggle('mobileWorkspace',visible);
   if(orders){
    const completed=!!find('#printBoard .pb-lane[data-stage="3"]');
    for(const button of [...dock.children].slice(1))button.hidden=completed;
   }
  }
  const observer=new MutationObserver(refresh);
  for(const node of [workspace,find(orders?'#pm-login':'#auth')])observer.observe(node,{attributes:true,attributeFilter:['hidden']});
  if(orders)observer.observe(find('#printBoard .pb-grid'),{childList:true});
  refresh();
 }
 function resize(){
  start();
  const dock=find('#mobileAppDock'),install=find('.mobileInstall');
  if(dock)dock.style.display=small.matches?'':'none';
  if(install)install.hidden=!small.matches;
  const store=find('.mobileStore');
  if(store)store.hidden=!small.matches;
  if(!small.matches)find('#mobileInstallHelp')?.close();
 }
 small.addEventListener('change',resize);resize();
})();