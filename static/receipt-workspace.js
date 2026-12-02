// Keep protected receipt attachments inside the authenticated application.
(()=>{
 const embedded=location.pathname==='/office-receipts';
 let viewer=null,objectUrl=null,pdfTask=null,printCleanup=null,restoreAllocationOverlay=null;
 const clear=()=>{printCleanup?.();if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=null;pdfTask?.destroy().catch(()=>{});pdfTask=null;};
 async function receiptBlob(id){
  const response=await window.ConnectionStatus.request('receipt-file/'+encodeURIComponent(id),{headers:{'X-Dispatch-Connection':connectionId},signal:AbortSignal.timeout(20000)});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw Error(data.error||(response.status===401?'Your session ended. Sign in again to view this receipt.':'Unable to open this receipt.'));}
  const blob=await response.blob();
  if(!['image/jpeg','image/png','image/gif','image/webp','application/pdf'].includes(blob.type))throw Error('This receipt format cannot be previewed.');
  return blob;
 }
 function closeViewer(force=false){
  if(viewer&&!force){if(viewer.allocationSaving){toast('Wait for the allocations to finish saving.');return false;}if(viewer.allocationDirty&&!confirm('Discard unsaved category allocations?'))return false;}
  if(viewer){changedForms.delete(viewer.querySelector('.receiptAllocationForm'));viewer.previewCleanup?.();viewer.close();viewer.remove();viewer=null;}restoreAllocationOverlay?.();restoreAllocationOverlay=null;clear();return true;
 }
 async function openAllocationEditor(d,id,content){
  d.classList.add('receiptAllocationViewer');
  if(embedded&&window.frameElement){
   const frame=window.frameElement,style=frame.getAttribute('style'),overflow=parent.document.body.style.overflow;
   frame.classList.add('receiptAllocationFullScreen');
   for(const [key,value] of Object.entries({position:'fixed',inset:'0',width:'100vw',height:'100dvh',minHeight:'0',zIndex:'2147483000'}))frame.style[key]=value;
   parent.document.body.style.overflow='hidden';document.body.classList.add('receiptAllocationExpanded');
   restoreAllocationOverlay=()=>{frame.classList.remove('receiptAllocationFullScreen');frame.style.cssText=style||'';parent.document.body.style.overflow=overflow;document.body.classList.remove('receiptAllocationExpanded');parent.dispatchEvent(new Event('resize'));};
  }
  const body=document.createElement('div');body.className='receiptAllocationBody';content.before(body);body.append(content);
  const panel=document.createElement('section');panel.className='receiptAllocationPanel';panel.innerHTML='<p role="status">Loading category allocations…</p>';body.append(panel);
  try{
   const data=await api('receipt-allocation/'+encodeURIComponent(id));if(viewer!==d)return;
   let revision=data.revision;
   panel.innerHTML=`<form class="receiptAllocationForm"><fieldset aria-label="Manage receipt categories / codes"><div class="receiptAllocationFields"><h3>Manage receipt categories / codes</h3><div class="receiptAllocationSettings"><label>Receipt total (USD)<input name="receipt_total" type="text" inputmode="decimal" required maxlength="10" placeholder="0.00" ${data.receipt.total_cents===null?'':'readonly'} value="${data.receipt.total_cents===null?'':(data.receipt.total_cents/100).toFixed(2)}"></label><label class="receiptAllocationRate">Tax rate (%)<input name="tax_rate" type="text" inputmode="decimal" required maxlength="7" pattern="[0-9]+([.][0-9]{1,3})?" value="${(data.tax_millis/1000).toFixed(3)}"></label><p data-total-help>${data.receipt.total_cents===null?'Enter the total printed on this older receipt. It will be recorded when you save.':'The original receipt total is retained.'} Enter line amounts before tax.</p></div><div class="receiptAllocationLines" aria-label="Receipt category line items"></div><dl class="receiptAllocationTotals" aria-live="polite"><div><dt>Receipt total</dt><dd data-receipt-total></dd></div><div><dt>Allocated including tax</dt><dd data-allocated-total></dd></div><div><dt data-remaining-label>Left to allocate</dt><dd data-remaining-total></dd></div></dl><div class="receiptAllocationActions"><button type="button" data-add-line>+ Add line item</button><button type="submit" class="primary">Save allocations</button></div><p class="receiptAllocationStatus" role="status"></p></div></fieldset></form>`;
   const form=panel.querySelector('form'),fieldset=form.querySelector('fieldset'),rows=form.querySelector('.receiptAllocationLines'),rateField=form.elements.tax_rate,totalField=form.elements.receipt_total,status=form.querySelector('[role=status]');
   const money=value=>{const match=/^(\d{1,7})(?:\.(\d{1,2}))?$|^\.(\d{1,2})$/.exec(value.trim());return match?Number(match[1]||0)*100+Number((match[2]||match[3]||'').padEnd(2,'0')):null;};
   const taxRate=()=>{const match=/^(\d{1,3})(?:\.(\d{1,3}))?$/.exec(rateField.value.trim());const rate=match?Number(match[1])*1000+Number((match[2]||'').padEnd(3,'0')):null;return rate!==null&&rate<=100000?rate:null;};
   const readRows=()=>[...rows.children].map(row=>({description:row.querySelector('[name=description]').value,category:row.querySelector('[name=category]').value,amount_cents:money(row.querySelector('[name=amount]').value),taxable:row.querySelector('[name=taxable]').checked}));
   const markDirty=()=>{d.allocationDirty=true;changedForms.set(form,formSnapshot(form));status.textContent='Unsaved changes.';};
   function recalculate(){
    const rate=taxRate();let allocated=0,valid=rate!==null;
    rateField.setCustomValidity(rate===null?'Enter a tax percentage from 0.000 to 100.000.':'');
    readRows().forEach((line,i)=>{
     const row=rows.children[i],amount=row.querySelector('[name=amount]'),output=row.querySelector('output'),detail=row.querySelector('[data-line-tax]');
     amount.setCustomValidity(line.amount_cents===null?'Enter an amount with no more than two decimal places.':'');
     if(line.amount_cents===null||(line.taxable&&rate===null)){valid=false;output.value='—';detail.textContent='Enter amount and tax rate';return;}
     const tax=line.taxable?Math.floor((line.amount_cents*rate+50000)/100000):0,total=line.amount_cents+tax;
     allocated+=total;output.value=receiptTotalLabel(total);detail.textContent=line.taxable?'Includes '+receiptTotalLabel(tax)+' tax':'No tax added';
    });
    const total=data.receipt.total_cents===null?money(totalField.value):data.receipt.total_cents;
    totalField.setCustomValidity(total===null||total>999999999?'Enter the receipt total with no more than two decimal places.':'');
    form.querySelector('[data-receipt-total]').textContent=receiptTotalLabel(total);
    form.querySelector('[data-allocated-total]').textContent=valid?receiptTotalLabel(allocated):'—';
    const remaining=total===null?null:total-allocated;
    form.querySelector('[data-remaining-label]').textContent=valid&&remaining<0?'Over receipt total':'Left to allocate';
    form.querySelector('[data-remaining-total]').textContent=valid&&remaining!==null?receiptTotalLabel(Math.abs(remaining)):'—';
    form.querySelector('[data-add-line]').disabled=rows.children.length>=100;
    return {valid:valid&&total!==null&&total<=999999999,allocated,remaining,total};
   }
   function addLine(line={description:'',category:'',amount_cents:null,taxable:true},focus=false){
    const row=document.createElement('div');row.className='receiptAllocationLine';
    row.innerHTML='<div class="receiptAllocationLineTop"><strong class="receiptLineNumber"></strong><button type="button" data-remove-line>Remove</button></div><label>Description (optional)<input name="description" type="text" maxlength="200"></label><label>Category<select name="category" required><option value="">Select a category</option></select></label><div class="receiptAllocationAmounts"><label>Amount before tax (USD)<input name="amount" type="text" inputmode="decimal" required maxlength="10" placeholder="0.00" pattern="([0-9]+([.][0-9]{1,2})?|[.][0-9]{1,2})"></label><div class="receiptLineExtended"><span>Total with tax</span><output aria-label="Line total including tax">—</output><small data-line-tax></small></div></div><label class="receiptTaxToggle"><input name="taxable" type="checkbox"> Add tax to this item</label>';
    row.querySelector('[name=description]').value=line.description;
    const category=row.querySelector('[name=category]');for(const name of data.categories)category.add(new Option(name,name));
    if(line.category&&!data.categories.includes(line.category))category.add(new Option(line.category+' (previous category)',line.category));category.value=line.category;
    row.querySelector('[name=amount]').value=line.amount_cents===null?'':(line.amount_cents/100).toFixed(2);row.querySelector('[name=taxable]').checked=line.taxable;
    row.querySelector('[name=amount]').addEventListener('blur',event=>{const cents=money(event.target.value);if(cents!==null)event.target.value=(cents/100).toFixed(2);});
    row.querySelector('[data-remove-line]').onclick=()=>{row.remove();renumber();markDirty();recalculate();form.querySelector('[data-add-line]').focus();};
    rows.append(row);renumber();if(focus){row.querySelector('[name=description]').focus();row.scrollIntoView({block:'nearest'});}
   }
   function renumber(){[...rows.children].forEach((row,i)=>{row.querySelector('.receiptLineNumber').textContent='Line '+(i+1);row.querySelector('[data-remove-line]').setAttribute('aria-label','Remove line '+(i+1));});}
   data.lines.forEach(line=>addLine(line));if(!data.lines.length)addLine();
   form.querySelector('[data-add-line]').onclick=()=>{if(rows.children.length>=100)return;addLine(undefined,true);markDirty();recalculate();};
   form.addEventListener('input',()=>{markDirty();recalculate();});form.addEventListener('change',()=>{markDirty();recalculate();});
   rateField.addEventListener('blur',()=>{const rate=taxRate();if(rate!==null)rateField.value=(rate/1000).toFixed(3);});
   form.onsubmit=async event=>{
    event.preventDefault();const totals=recalculate();if(!totals.valid||!form.reportValidity())return;
    if(totals.remaining<0){status.textContent='The allocated total including tax exceeds the receipt total. Adjust the amounts or tax rate.';return;}
    const payload={revision,tax_millis:taxRate(),lines:readRows()};if(data.receipt.total_cents===null)payload.receipt_total_cents=totals.total;d.allocationSaving=true;fieldset.disabled=true;status.textContent='Saving allocations…';
    try{
     const saved=await api('receipt-allocation/'+encodeURIComponent(id),payload);if(viewer!==d)return;
     revision=saved.revision;data.receipt=saved.receipt;totalField.value=(data.receipt.total_cents/100).toFixed(2);totalField.readOnly=true;form.querySelector('[data-total-help]').textContent='The recorded receipt total is retained. Enter line amounts before tax.';d.allocationDirty=false;changedForms.delete(form);
     if(!allReceipts.hidden)loadAllReceipts();
     status.textContent=saved.remaining_cents===0?'Saved. The allocations match the receipt total.':'Saved partial allocation. '+receiptTotalLabel(saved.remaining_cents)+' remains to allocate.';
    }catch(error){if(viewer===d)status.textContent=error.message;}
    finally{d.allocationSaving=false;fieldset.disabled=false;recalculate();}
   };
   recalculate();
   if(!data.categories.length)status.textContent='Ask an administrator to configure receipt categories before adding allocations.';
   else if(data.updated_by)status.textContent='Last saved by '+data.updated_by+'.';
  }catch(error){if(viewer===d)panel.querySelector('[role=status]').textContent=error.message;}
 }
 function enableReceiptNavigation(d,preview,content,canvas){
  const images=[...canvas.querySelectorAll('img')],width=Math.max(...images.map(img=>img.naturalWidth));
  if(!images.length||!width)return;
  let scale=1,fitted=true,drag=null;
  const output=preview.querySelector('[data-receipt-zoom-value]');
  for(const img of images){img.draggable=false;img.style.width=(img.naturalWidth/width*100)+'%';}
  const apply=()=>{canvas.style.width=(width*scale)+'px';output.value=Math.round(scale*100)+'%';};
  const fit=()=>{fitted=true;scale=Math.min(1,(content.clientWidth-24)/width,(content.clientHeight-24)/images[0].naturalHeight);scale=Math.max(.05,scale);apply();content.scrollLeft=content.scrollTop=0;};
  function zoom(next,x,y){
   const rect=canvas.getBoundingClientRect(),view=content.getBoundingClientRect();x??=view.left+content.clientWidth/2;y??=view.top+content.clientHeight/2;
   const rx=(x-rect.left)/rect.width,ry=(y-rect.top)/rect.height;
   fitted=false;scale=Math.max(.05,Math.min(4,next));apply();
   const after=canvas.getBoundingClientRect();content.scrollLeft+=after.left+rx*after.width-x;content.scrollTop+=after.top+ry*after.height-y;
  }
  preview.querySelector('[data-receipt-zoom-in]').onclick=()=>zoom(scale*1.25);
  preview.querySelector('[data-receipt-zoom-out]').onclick=()=>zoom(scale/1.25);
  preview.querySelector('[data-receipt-fit]').onclick=fit;
  content.addEventListener('wheel',event=>{if(event.ctrlKey){event.preventDefault();zoom(scale*(event.deltaY<0?1.15:1/1.15),event.clientX,event.clientY);}},{passive:false});
  content.addEventListener('pointerdown',event=>{if(!event.isPrimary||event.button!==0)return;drag={id:event.pointerId,x:event.clientX,y:event.clientY,left:content.scrollLeft,top:content.scrollTop};content.setPointerCapture(event.pointerId);content.classList.add('dragging');event.preventDefault();content.focus({preventScroll:true});});
  content.addEventListener('pointermove',event=>{if(drag?.id!==event.pointerId)return;content.scrollLeft=drag.left+drag.x-event.clientX;content.scrollTop=drag.top+drag.y-event.clientY;});
  const endDrag=()=>{drag=null;content.classList.remove('dragging');};
  for(const event of ['pointerup','pointercancel','lostpointercapture'])content.addEventListener(event,endDrag);
  content.addEventListener('keydown',event=>{if(['+','=','-','0'].includes(event.key)){event.preventDefault();if(event.key==='0')fit();else zoom(scale*(event.key==='-'?1/1.25:1.25));}});
  const resize=new ResizeObserver(()=>{if(fitted&&viewer===d)fit();});resize.observe(content);d.previewCleanup=()=>resize.disconnect();
  preview.querySelectorAll('button').forEach(button=>button.disabled=false);fit();
 }
 async function openReceipt(link){
  if(!closeViewer())return;
  const id=new URL(link.href,location.href).pathname.split('/').pop();
  const filename=link.dataset.filename||link.textContent.trim()||'Receipt';
  const d=document.createElement('dialog');viewer=d;d.id='receiptViewer';d.setAttribute('aria-labelledby','receiptViewerTitle');
  d.innerHTML='<header><div><span>RECEIPTS &amp; ACCOUNTING</span><h2 id="receiptViewerTitle"></h2></div><button type="button" data-receipt-close>Close</button></header><p id="receiptViewerStatus" role="status">Opening receipt…</p><section class="receiptPreview" aria-label="Receipt preview"><div class="receiptPreviewTools"><button type="button" data-receipt-zoom-out aria-label="Zoom out" disabled>−</button><output data-receipt-zoom-value aria-label="Receipt zoom">—</output><button type="button" data-receipt-zoom-in aria-label="Zoom in" disabled>+</button><button type="button" data-receipt-fit disabled>Fit receipt</button><span>Drag to move · Ctrl + scroll to zoom</span></div><div id="receiptViewerContent" tabindex="0" role="region" aria-label="Receipt image. Drag to move; use plus and minus to zoom."><div class="receiptPreviewCanvas"></div></div></section><footer><button type="button" data-receipt-save disabled>Save copy</button><button type="button" data-receipt-print disabled>Print receipt</button></footer>';
  d.querySelector('h2').textContent=filename;document.body.append(d);d.showModal();
  d.querySelector('[data-receipt-close]').onclick=()=>closeViewer();d.oncancel=e=>{e.preventDefault();closeViewer();};
  const status=d.querySelector('[role=status]'),content=d.querySelector('#receiptViewerContent'),preview=d.querySelector('.receiptPreview'),canvasRoot=d.querySelector('.receiptPreviewCanvas');
  if(link.hasAttribute('data-receipt-allocation'))openAllocationEditor(d,id,preview);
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
     const img=document.createElement('img');img.alt=`${filename} · Page ${pageNumber} of ${pdf.numPages}`;img.className='receiptPdfPage';img.src=canvas.toDataURL('image/png');canvasRoot.append(img);await img.decode();page.cleanup();canvas.width=canvas.height=0;
    }
    status.textContent=`${pdf.numPages} page(s) · Print includes every page. Save copy keeps the original PDF.`;
   }else{
    objectUrl=URL.createObjectURL(loaded);const img=document.createElement('img');img.alt=filename;img.src=objectUrl;canvasRoot.append(img);await img.decode();
    status.textContent='Original receipt · saved securely on the Operations server.';
   }
   if(viewer!==d)return;enableReceiptNavigation(d,preview,content,canvasRoot);d.querySelectorAll('footer button').forEach(b=>b.disabled=false);
  }catch(error){if(viewer!==d)return;status.textContent=error.message;d.querySelector('[data-receipt-print]').disabled=true;}
  d.querySelector('[data-receipt-print]').onclick=async()=>{
   try{
    await receiptBlob(id);if(viewer!==d)return;
    printCleanup?.();
    const print=document.createElement('section');print.id='receiptAttachmentPrint';
    for(const img of content.querySelectorAll('img')){const copy=img.cloneNode();copy.style.removeProperty('width');print.append(copy);}document.body.append(print);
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
 new MutationObserver(()=>{if(!$('auth').hidden)closeViewer(true);}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 window.addEventListener('pagehide',()=>{restoreAllocationOverlay?.();restoreAllocationOverlay=null;});
 // The accounting table reads the same receipts and attachments as Operations.
 const allReceipts=document.createElement('section');allReceipts.id='allReceipts';allReceipts.hidden=true;
 allReceipts.innerHTML=`<div class="receiptTableHeading"><div><p class="eyebrow">ACCOUNTING · ALL EMPLOYEES</p><h1>All submitted receipts</h1><p>Shared across Operations and OFFICE. Open a receipt to save or print the original.</p></div><button type="button" id="allReceiptsBack">Accounting home</button></div>
 <form id="allReceiptFilters" class="panel"><label class="receiptSearchLabel">Search receipts<input name="search" type="search" placeholder="Employee, file name or category" maxlength="200"></label><label>From date<input name="from" type="date"></label><label>Through date<input name="to" type="date"></label><label>Category<select name="category"><option value="">All categories</option></select></label><label>Reimbursement<select name="reimbursement"><option value="">All receipts</option><option value="required">Required</option><option value="not-required">Not required</option></select></label><div class="receiptFilterActions"><button type="submit">Apply filters</button><button type="button" id="allReceiptClear">Clear</button></div></form>
 <div class="receiptTablePanel"><div class="receiptTableToolbar"><p id="allReceiptSelection" role="status">No receipts selected</p><div><button type="button" id="allReceiptRefresh">Refresh</button><button type="button" id="allReceiptSave" disabled>Save list (CSV)</button><button type="button" id="allReceiptPrint" disabled>Print list</button></div></div>
 <p id="allReceiptStatus" role="status" aria-live="polite"></p><div class="receiptTableScroll" role="region" aria-label="Submitted receipts table" tabindex="0"><table id="allReceiptTable"><caption class="receiptVisuallyHidden">All submitted employee receipts. Select rows to save or print their list; use View to open an original receipt.</caption><thead><tr><th class="receiptCheckCell"><input id="allReceiptSelectPage" type="checkbox" aria-label="Select all receipts on this page"></th><th scope="col" data-receipt-column="filename"><button type="button" data-receipt-sort="filename">Receipt file <span aria-hidden="true">↕</span></button></th><th scope="col" data-receipt-column="date" aria-sort="descending"><button type="button" data-receipt-sort="date">Submitted <span aria-hidden="true">↓</span></button></th><th scope="col" data-receipt-column="employee"><button type="button" data-receipt-sort="employee">Employee <span aria-hidden="true">↕</span></button></th><th scope="col" data-receipt-column="category"><button type="button" data-receipt-sort="category">Category <span aria-hidden="true">↕</span></button></th><th scope="col" data-receipt-column="amount"><button type="button" data-receipt-sort="amount">Receipt total <span aria-hidden="true">↕</span></button></th><th scope="col" data-receipt-column="reimbursement"><button type="button" data-receipt-sort="reimbursement">Reimbursement <span aria-hidden="true">↕</span></button></th><th scope="col">Action</th></tr></thead><tbody id="allReceiptRows"></tbody></table></div>
 <div class="receiptTablePaging"><span id="allReceiptCount">0 receipts</span><label>Rows per page<select id="allReceiptLimit"><option>25</option><option>50</option><option>100</option></select></label><div><button type="button" id="allReceiptPrevious" disabled>‹ Previous</button><span id="allReceiptPage">Page 1 of 1</span><button type="button" id="allReceiptNext" disabled>Next ›</button></div></div></div>`;
 receiptHistory.after(allReceipts);
 const tableFilters=$('allReceiptFilters'),selected=new Set();
 let tableRows=[],tableTotal=0,tableOffset=0,tableSort='date',tableDirection='desc',tableRequest=0,tableBusy=false,tablePrintCleanup=null;
 const receiptCells=row=>[row.filename,new Date(row.at*1000).toLocaleString(),row.actor,row.category,receiptTotalLabel(row.total_cents),row.reimbursement_required?'Required':'Not required'];
 function updateSelection(){
  $('allReceiptSelection').textContent=selected.size?`${selected.size} selected on this page · Save or print the selected list`:'No receipts selected · Save or print the displayed list';
  const check=$('allReceiptSelectPage');check.checked=!!tableRows.length&&selected.size===tableRows.length;check.indeterminate=selected.size>0&&selected.size<tableRows.length;check.disabled=tableBusy||!tableRows.length;
  for(const row of $('allReceiptRows').querySelectorAll('[data-receipt-row]')){const checked=selected.has(row.dataset.receiptRow);row.classList.toggle('receiptSelected',checked);row.querySelector('input').checked=checked;}
  for(const id of ['allReceiptSave','allReceiptPrint'])$(id).disabled=tableBusy||!tableRows.length;
 }
 function resetTable(){tableRequest++;tableRows=[];tableTotal=0;tableOffset=0;selected.clear();tableBusy=false;$('allReceiptRows').replaceChildren();$('allReceiptCount').textContent='0 receipts';$('allReceiptPage').textContent='Page 1 of 1';$('allReceiptStatus').textContent='';$('allReceiptPrevious').disabled=$('allReceiptNext').disabled=true;updateSelection();tablePrintCleanup?.();}
 async function loadAllReceipts(){
  const request=++tableRequest,limit=Number($('allReceiptLimit').value);
  tableBusy=true;tableRows=[];selected.clear();updateSelection();$('allReceiptPrevious').disabled=$('allReceiptNext').disabled=true;
  $('allReceiptRows').replaceChildren();$('allReceiptCount').textContent='Loading receipts…';$('allReceiptStatus').textContent='Loading submitted receipts…';$('allReceiptTable').setAttribute('aria-busy','true');
  const query=new URLSearchParams(new FormData(tableFilters));query.set('scope','all');query.set('offset',tableOffset);query.set('limit',limit);query.set('sort',tableSort);query.set('direction',tableDirection);
  try{
   const data=await api('receipts?'+query);if(request!==tableRequest||allReceipts.hidden||!user)return;
   if(!data.can_view_all)throw Error('Permission to view all users’ receipts is required.');
   tableRows=data.receipts;tableTotal=data.total;tableOffset=data.offset;
   if(tableOffset>=tableTotal&&tableOffset>0){tableOffset=Math.max(0,Math.floor((tableTotal-1)/limit)*limit);return loadAllReceipts();}
   $('allReceiptRows').innerHTML=tableRows.map(row=>`<tr data-receipt-row="${esc(row.id)}"><td class="receiptCheckCell"><input type="checkbox" aria-label="Select ${esc(row.filename)}"></td><td class="receiptFileCell"><strong>${esc(row.filename)}</strong><small>${row.filename.toLowerCase().endsWith('.pdf')?'PDF document':'Receipt image'}</small></td><td><time datetime="${new Date(row.at*1000).toISOString()}">${esc(new Date(row.at*1000).toLocaleDateString())}</time><small>${esc(new Date(row.at*1000).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}))}</small></td><td>${esc(row.actor)}${row.guest_assigned?'<small>Assigned by guest</small>':''}</td><td>${esc(row.category)}</td><td class="receiptAmount">${esc(receiptTotalLabel(row.total_cents))}</td><td><span class="receiptReimbursement ${row.reimbursement_required?'required':''}">${row.reimbursement_required?'Required':'Not required'}</span></td><td><a class="receiptViewLink" data-filename="${esc(row.filename)}" href="/api/receipt-file/${encodeURIComponent(row.id)}" aria-label="View ${esc(row.filename)}">View ↗</a>${receiptAllocationLink(row)}</td></tr>`).join('')||'<tr><td colspan="8" class="receiptTableEmpty">No receipts match these filters.</td></tr>';
   $('allReceiptCount').textContent=tableTotal?`${tableOffset+1}–${tableOffset+tableRows.length} of ${tableTotal} receipts`:'0 receipts';
   $('allReceiptPage').textContent=`Page ${Math.floor(tableOffset/limit)+1} of ${Math.max(1,Math.ceil(tableTotal/limit))}`;
   $('allReceiptPrevious').disabled=tableOffset===0;$('allReceiptNext').disabled=tableOffset+tableRows.length>=tableTotal;
   $('allReceiptStatus').textContent='';
  }catch(error){if(request!==tableRequest)return;tableRows=[];tableTotal=0;$('allReceiptRows').replaceChildren();$('allReceiptCount').textContent='Receipts unavailable';$('allReceiptStatus').textContent=error.message+' Use Refresh to try again.';}
  finally{if(request===tableRequest){tableBusy=false;$('allReceiptTable').removeAttribute('aria-busy');updateSelection();}}
 }
 async function openAllReceipts(){
  if(!user||!can('view_all_receipts')){toast('Permission to view all users’ receipts is required.');return;}
  if(storeSection('receipts')===false)return;
  $('receipts').hidden=true;receiptHistory.hidden=true;allReceipts.hidden=false;setSectionHeader('All submitted receipts','receipts');
  tableOffset=0;
  // Loading categories must not prevent access to historical receipt records.
  api('receipt-categories').then(data=>{const field=tableFilters.elements.category,value=field.value;field.replaceChildren(new Option('All categories',''));for(const category of data.categories)field.add(new Option(category,category));field.value=value;}).catch(()=>{});
  await loadAllReceipts();
 }
 tableFilters.onsubmit=e=>{e.preventDefault();tableOffset=0;loadAllReceipts();};
 $('allReceiptClear').onclick=()=>{tableFilters.reset();tableOffset=0;loadAllReceipts();};
 $('allReceiptRefresh').onclick=()=>loadAllReceipts();
 $('allReceiptLimit').onchange=()=>{tableOffset=0;loadAllReceipts();};
 $('allReceiptPrevious').onclick=()=>{tableOffset=Math.max(0,tableOffset-Number($('allReceiptLimit').value));loadAllReceipts();};
 $('allReceiptNext').onclick=()=>{tableOffset+=Number($('allReceiptLimit').value);loadAllReceipts();};
 $('allReceiptsBack').onclick=()=>{if(embedded&&parent!==window&&typeof parent.officeHome==='function')parent.officeHome('accounting');else storeSection('receipts');};
 $('allReceiptTable').addEventListener('click',event=>{
  const sort=event.target.closest('[data-receipt-sort]');
  if(sort){tableDirection=tableSort===sort.dataset.receiptSort&&tableDirection==='asc'?'desc':'asc';tableSort=sort.dataset.receiptSort;tableOffset=0;for(const th of allReceipts.querySelectorAll('[data-receipt-column]')){const active=th.dataset.receiptColumn===tableSort;th.setAttribute('aria-sort',active?(tableDirection==='asc'?'ascending':'descending'):'none');th.querySelector('span').textContent=active?(tableDirection==='asc'?'↑':'↓'):'↕';}loadAllReceipts();return;}
  const row=event.target.closest('[data-receipt-row]');if(!row||event.target.closest('a,button')||tableBusy)return;
  const id=row.dataset.receiptRow;selected.has(id)?selected.delete(id):selected.add(id);updateSelection();
 });
 $('allReceiptSelectPage').onchange=event=>{selected.clear();if(event.target.checked)for(const row of tableRows)selected.add(row.id);updateSelection();};
 const exportRows=()=>selected.size?tableRows.filter(row=>selected.has(row.id)):tableRows;
 const exportHeadings=['Receipt file','Submitted','Employee','Category','Receipt total (USD)','Reimbursement'];
 async function validateTableAccess(){await api('receipts?scope=all&limit=1');if(!user||allReceipts.hidden)throw Error('Open the receipt list and try again.');}
 $('allReceiptSave').onclick=async()=>{
  const rows=exportRows();if(!rows.length)return;
  try{await validateTableAccess();const cell=value=>'"'+String(/^[=+\-@\t\r\n]/.test(String(value))?"'"+value:value).replaceAll('"','""')+'"';const csv='\ufeff'+[exportHeadings,...rows.map(receiptCells)].map(row=>row.map(cell).join(',')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),link=document.createElement('a');link.href=url;link.download='Submitted-receipts-'+new Date().toISOString().slice(0,10)+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),60000);$('allReceiptStatus').textContent=`Saved list requested: ${rows.length} receipt(s). Use View to save an original receipt.`;}catch(error){resetTable();$('allReceiptStatus').textContent=error.message;}
 };
 $('allReceiptPrint').onclick=async()=>{
  const rows=exportRows();if(!rows.length)return;
  try{await validateTableAccess();tablePrintCleanup?.();const print=document.createElement('section');print.id='receiptListPrint';print.innerHTML='<h1>Submitted receipts</h1><p>'+esc(`${rows.length} receipt(s) · ${selected.size?'Selected rows':'Displayed page'} · ${new Date().toLocaleString()}`)+'</p><table><thead><tr>'+exportHeadings.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+receiptCells(row).map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';document.body.append(print);document.body.classList.add('printingReceiptList');const cleanup=()=>{print.remove();document.body.classList.remove('printingReceiptList');window.removeEventListener('afterprint',cleanup);tablePrintCleanup=null;};tablePrintCleanup=cleanup;window.addEventListener('afterprint',cleanup,{once:true});try{window.print();}catch(error){cleanup();throw error;}}catch(error){resetTable();$('allReceiptStatus').textContent=error.message;}
 };
 const allButton=document.createElement('button');allButton.type='button';allButton.id='receiptAllOpen';allButton.textContent='All submitted receipts';allButton.hidden=true;allButton.onclick=openAllReceipts;receiptActions.append(allButton);
 // Filters and selection never count as unsaved receipt edits.
 tableFilters.addEventListener('input',()=>changedForms.delete(tableFilters));tableFilters.addEventListener('change',()=>changedForms.delete(tableFilters));
 new MutationObserver(()=>{if(!$('auth').hidden){allReceipts.hidden=true;resetTable();tableFilters.reset();allButton.hidden=true;}}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 const reports=document.createElement('button');reports.id='receiptReportsOpen';reports.type='button';reports.textContent='Receipt reports';reports.onclick=()=>openReceiptHistory(true);receiptActions.append(reports);
 const categories=document.createElement('button');categories.type='button';categories.id='receiptCategoriesOpen';categories.textContent='Receipt categories / codes';categories.hidden=true;receiptActions.append(categories);
 categories.onclick=async()=>{
  if(!user?.admin||storeSection('receipts')===false)return;$('receipts').hidden=true;
  let root=$('receiptCategoryWorkspace');if(!root){root=document.createElement('section');root.id='receiptCategoryWorkspace';$('receipts').after(root);root.innerHTML='<button type="button" data-back>Return to Receipts &amp; Accounting</button><h1>Receipt categories / codes</h1><p>These choices are shared with Operations and all receipt submitters. Multiple Categories is always the first upload choice.</p><form><label>One category or code per line<textarea name="categories" rows="8" maxlength="20200"></textarea></label><button type="submit">Save receipt categories</button><button type="reset">Discard changes</button></form><p role="status"></p>';root.querySelector('[data-back]').onclick=()=>storeSection('receipts');}
  root.hidden=false;const form=root.querySelector('form'),status=root.querySelector('[role=status]');
  try{const data=await api('receipt-categories');form.elements.categories.value=form.elements.categories.defaultValue=(data.configured_categories||data.categories).join('\n');changedForms.delete(form);status.textContent='';}catch(error){status.textContent=error.message;}
  form.onsubmit=async e=>{e.preventDefault();try{await api('admin/receipt-categories',{categories:form.elements.categories.value.split('\n').map(x=>x.trim()).filter(Boolean)});form.elements.categories.defaultValue=form.elements.categories.value;changedForms.delete(form);status.textContent='Receipt categories saved.';}catch(error){status.textContent=error.message;}};
 };
 const previousSection=storeSection;
 storeSection=function(...args){if($('receiptCategoryWorkspace')){const form=$('receiptCategoryWorkspace').querySelector('form');if(changedForms.has(form)&&!$('receiptCategoryWorkspace').hidden){toast('Save or discard the receipt category changes first.');return false;}$('receiptCategoryWorkspace').hidden=true;}const result=previousSection(...args);if(result===false)return false;allReceipts.hidden=true;tableRequest++;reports.hidden=!user;categories.hidden=!user?.admin;allButton.hidden=!user||!can('view_all_receipts');return result;};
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
   storeSection('receipts');matchOfficeTheme();if(location.hash==='#all')await openAllReceipts();
  };
 }
})();
