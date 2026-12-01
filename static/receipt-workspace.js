// Keep protected receipt attachments inside the authenticated application.
(()=>{
 const embedded=location.pathname==='/office-receipts';
 let viewer=null,objectUrl=null,pdfTask=null,printCleanup=null;
 const clear=()=>{printCleanup?.();if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=null;pdfTask?.destroy().catch(()=>{});pdfTask=null;};
 async function receiptBlob(id){
  const response=await window.ConnectionStatus.request('receipt-file/'+encodeURIComponent(id),{headers:{'X-Dispatch-Connection':connectionId},signal:AbortSignal.timeout(20000)});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw Error(data.error||(response.status===401?'Your session ended. Sign in again to view this receipt.':'Unable to open this receipt.'));}
  const blob=await response.blob();
  if(!['image/jpeg','image/png','image/gif','image/webp','application/pdf'].includes(blob.type))throw Error('This receipt format cannot be previewed.');
  return blob;
 }
 function closeViewer(){if(viewer){viewer.close();viewer.remove();viewer=null;}clear();}
 async function openReceipt(link){
  closeViewer();
  const id=new URL(link.href,location.href).pathname.split('/').pop();
  const filename=link.dataset.filename||link.textContent.trim()||'Receipt';
  const d=document.createElement('dialog');viewer=d;d.id='receiptViewer';d.setAttribute('aria-labelledby','receiptViewerTitle');
  d.innerHTML='<header><div><span>RECEIPTS &amp; ACCOUNTING</span><h2 id="receiptViewerTitle"></h2></div><button type="button" data-receipt-close>Close</button></header><p id="receiptViewerStatus" role="status">Opening receipt…</p><div id="receiptViewerContent"></div><footer><button type="button" data-receipt-save disabled>Save copy</button><button type="button" data-receipt-print disabled>Print receipt</button></footer>';
  d.querySelector('h2').textContent=filename;document.body.append(d);d.showModal();
  d.querySelector('[data-receipt-close]').onclick=closeViewer;d.oncancel=e=>{e.preventDefault();closeViewer();};
  const status=d.querySelector('[role=status]'),content=d.querySelector('#receiptViewerContent');
  try{
   const loaded=await receiptBlob(id);if(viewer!==d)return;
   d.querySelector('[data-receipt-save]').onclick=async()=>{
    try{const blob=await receiptBlob(id);if(viewer!==d)return;const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);status.textContent='Save requested. Choose where to keep your copy if prompted.';}catch(error){if(viewer===d)status.textContent=error.message;}
   };
   d.querySelector('[data-receipt-save]').disabled=false;
   if(loaded.type==='application/pdf'){
    const pdfjs=await import('/receipt-pdf/pdf.mjs').catch(()=>{throw Error('PDF preview needs the current full Operations server installer. Use Save copy to open and print this PDF in your PDF application.');});pdfjs.GlobalWorkerOptions.workerSrc='/receipt-pdf/pdf.worker.mjs';
    if(viewer!==d)return;
    pdfTask=pdfjs.getDocument({data:new Uint8Array(await loaded.arrayBuffer()),isEvalSupported:false,useWasm:false,disableFontFace:true,standardFontDataUrl:'/receipt-pdf/standard_fonts/'});
    const pdf=await pdfTask.promise;
    if(pdf.numPages>50)throw Error('This PDF has more than 50 pages. Use Save copy to open the complete document.');
    for(let pageNumber=1;pageNumber<=pdf.numPages;pageNumber++){
     if(viewer!==d)return;status.textContent=`Preparing page ${pageNumber} of ${pdf.numPages}…`;
     const page=await pdf.getPage(pageNumber),base=page.getViewport({scale:1}),viewport=page.getViewport({scale:Math.min(2,1800/Math.max(base.width,base.height))});
     const canvas=document.createElement('canvas');canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
     await page.render({canvasContext:canvas.getContext('2d'),viewport}).promise;if(viewer!==d)return;
     const img=document.createElement('img');img.alt=`${filename} · Page ${pageNumber} of ${pdf.numPages}`;img.className='receiptPdfPage';img.src=canvas.toDataURL('image/png');content.append(img);await img.decode();page.cleanup();canvas.width=canvas.height=0;
    }
    status.textContent=`${pdf.numPages} page(s) · Print includes every page. Save copy keeps the original PDF.`;
   }else{
    objectUrl=URL.createObjectURL(loaded);const img=document.createElement('img');img.alt=filename;img.src=objectUrl;content.append(img);await img.decode();
    status.textContent='Original receipt · saved securely on the Operations server.';
   }
   if(viewer!==d)return;d.querySelectorAll('footer button').forEach(b=>b.disabled=false);
  }catch(error){if(viewer!==d)return;status.textContent=error.message;d.querySelector('[data-receipt-print]').disabled=true;}
  d.querySelector('[data-receipt-print]').onclick=async()=>{
   try{
    await receiptBlob(id);if(viewer!==d)return;
    printCleanup?.();
    const print=document.createElement('section');print.id='receiptAttachmentPrint';
    for(const img of content.querySelectorAll('img'))print.append(img.cloneNode());document.body.append(print);
    await Promise.all([...print.querySelectorAll('img')].map(img=>img.decode()));
    document.body.classList.add('printingReceiptAttachment');
    const cleanup=()=>{document.body.classList.remove('printingReceiptAttachment');print.remove();window.removeEventListener('afterprint',cleanup);printCleanup=null;};
    printCleanup=cleanup;
    window.addEventListener('afterprint',cleanup,{once:true});
    try{window.print();}catch(error){cleanup();throw error;}
   }catch(error){status.textContent=error.message;}
  };
 }
 document.addEventListener('click',event=>{
  const link=event.target.closest('a[href]');if(!link)return;
  const url=new URL(link.href,location.href);
  if(url.origin!==location.origin||!/^\/api\/(?:admin\/)?receipt-file\/[a-f0-9]{32}$/.test(url.pathname))return;
  event.preventDefault();openReceipt(link);
 });
 // Also remove previews if another operation expires the current sign-in.
 new MutationObserver(()=>{if(!$('auth').hidden)closeViewer();}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 const reports=document.createElement('button');reports.id='receiptReportsOpen';reports.type='button';reports.textContent='Receipt reports';reports.onclick=()=>openReceiptHistory(true);receiptActions.append(reports);
 const categories=document.createElement('button');categories.type='button';categories.id='receiptCategoriesOpen';categories.textContent='Receipt categories / codes';categories.hidden=true;receiptActions.append(categories);
 categories.onclick=async()=>{
  if(!user?.admin||storeSection('receipts')===false)return;$('receipts').hidden=true;
  let root=$('receiptCategoryWorkspace');if(!root){root=document.createElement('section');root.id='receiptCategoryWorkspace';$('receipts').after(root);root.innerHTML='<button type="button" data-back>Return to Receipts &amp; Accounting</button><h1>Receipt categories / codes</h1><p>These choices are shared with Operations and all receipt submitters.</p><form><label>One category or code per line<textarea name="categories" rows="8" maxlength="20200"></textarea></label><button type="submit">Save receipt categories</button><button type="reset">Discard changes</button></form><p role="status"></p>';root.querySelector('[data-back]').onclick=()=>storeSection('receipts');}
  root.hidden=false;const form=root.querySelector('form'),status=root.querySelector('[role=status]');
  try{const data=await api('receipt-categories');form.elements.categories.value=form.elements.categories.defaultValue=data.categories.join('\n');changedForms.delete(form);status.textContent='';}catch(error){status.textContent=error.message;}
  form.onsubmit=async e=>{e.preventDefault();try{await api('admin/receipt-categories',{categories:form.elements.categories.value.split('\n').map(x=>x.trim()).filter(Boolean)});form.elements.categories.defaultValue=form.elements.categories.value;changedForms.delete(form);status.textContent='Receipt categories saved.';}catch(error){status.textContent=error.message;}};
 };
 const previousSection=storeSection;
 storeSection=function(...args){if($('receiptCategoryWorkspace')){const form=$('receiptCategoryWorkspace').querySelector('form');if(changedForms.has(form)&&!$('receiptCategoryWorkspace').hidden){toast('Save or discard the receipt category changes first.');return false;}$('receiptCategoryWorkspace').hidden=true;}previousSection(...args);reports.hidden=!user;categories.hidden=!user?.admin;};
 if(embedded){
  document.body.classList.add('officeReceiptsEmbed');document.title='CoastYouth Retail OFFICE · Receipts & Accounting';
  const matchOfficeTheme=()=>{
   if(window.parent===window)return;
   for(const [local,outer] of [[document.documentElement,parent.document.documentElement],[document.body,parent.document.body]])for(const key of ['theme','retailTheme']){if(outer.dataset[key])local.dataset[key]=outer.dataset[key];else delete local.dataset[key];}
   const palette=parent.getComputedStyle(parent.document.body);
   for(const key of ['bg','head','surface','text','muted','border','action','accent'])document.body.style.setProperty('--rt-'+key,palette.getPropertyValue('--rt-'+key));
   for(const [key,retail] of [['bg','bg'],['panel','surface'],['text','text'],['muted','muted'],['border','border'],['line','border'],['accent','accent']])document.body.style.setProperty('--'+key,palette.getPropertyValue('--rt-'+retail));
  };
  const beforeTheme=opsRetailTheme;opsRetailTheme=async function(){await beforeTheme();matchOfficeTheme();};
  if(window.parent!==window){const observer=new MutationObserver(matchOfficeTheme);for(const element of [parent.document.documentElement,parent.document.body])observer.observe(element,{attributes:true,attributeFilter:['data-theme','data-retail-theme']});window.addEventListener('pagehide',()=>observer.disconnect(),{once:true});}
  chooseLanding=async function(){
   if(!user)return;
   if(!can('view_all_receipts')){storeSection('receipts');$('receipts').hidden=true;receiptHistory.hidden=false;$('receiptHistoryFilters').hidden=true;$('receiptHistoryResults').replaceChildren();$('receiptHistorySummary').textContent='Permission to view all users’ receipts is required for OFFICE accounting.';return;}
   storeSection('receipts');matchOfficeTheme();
  };
 }
})();
