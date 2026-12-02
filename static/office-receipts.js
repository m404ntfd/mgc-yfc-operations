// Reuse the Operations receipt workspace and its server-enforced permissions.
if(officeMode){
 officeCards.push({section:'accounting',title:'Receipts & Accounting',description:'Review submitted receipts, reimbursement requests and attachments. Save copies or print for your records.',icon:'▤',action:'receipt-accounting',permission:'view_all_receipts',keywords:'expense reimbursement accounting employee receipts download save print'});
 officeCards.push({section:'accounting',title:'All submitted receipts',description:'Search every employee’s receipts in a sortable table. View, save or print the original documents.',icon:'▤',action:'receipt-all',permission:'view_all_receipts',keywords:'all submitted expense reimbursement accounting employee receipts list table download print'});
 let receiptFrame=null;
 const fitReceipts=()=>{if(receiptFrame&&!receiptFrame.hidden)receiptFrame.style.height=receiptFrame.classList.contains('receiptAllocationFullScreen')?'100dvh':Math.max(360,innerHeight-receiptFrame.getBoundingClientRect().top-42)+'px';};
 window.addEventListener('resize',fitReceipts);
 const previousUnfinished=unfinished;
 unfinished=function(){return previousUnfinished()||!!receiptFrame?.contentWindow?.hasUnfinishedWork?.();};
 const previousAction=officeAction;
 officeAction=async function(action){
  if(!['receipt-accounting','receipt-all'].includes(action)){
   if(receiptFrame&&!receiptFrame.hidden&&unfinished()){posMessage('Save or discard your receipt changes first.');return;}
   if(receiptFrame)receiptFrame.hidden=true;
   $('officeWork').classList.remove('officeReceiptTable');
   return previousAction(action);
  }
  if(!can('view_all_receipts')){posMessage('Ask an administrator for permission to view all users’ receipts.');return;}
  if(!navigationAllowed()||unfinished())return;
  $('officeTiles').hidden=true;$('officeWork').hidden=false;
  for(const id of ['officeForms','officeCatalog','officeUsers','retailEditor','flowOffice','officeExpansion'])if($(id))$(id).hidden=true;
  if(typeof officeTimeFrame!=='undefined'&&officeTimeFrame)officeTimeFrame.hidden=true;
  if(typeof officeSecurityFrame!=='undefined'&&officeSecurityFrame)officeSecurityFrame.hidden=true;
  const title=action==='receipt-all'?'All submitted receipts':'Receipts & Accounting',src='/office-receipts'+(action==='receipt-all'?'#all':'');
  $('officeWork').classList.toggle('officeReceiptTable',action==='receipt-all');
  $('officeWorkTitle').textContent=title;
  if(receiptFrame&&receiptFrame.getAttribute('src')!==src){receiptFrame.remove();receiptFrame=null;}
  if(!receiptFrame){receiptFrame=document.createElement('iframe');receiptFrame.id='officeReceiptsFrame';receiptFrame.title=title;receiptFrame.src=src;$('officeWork').append(receiptFrame);}
  receiptFrame.hidden=false;requestAnimationFrame(fitReceipts);
 };
 const previousHome=officeHome;
 officeHome=function(...args){if(receiptFrame&&!receiptFrame.hidden&&unfinished()){posMessage('Save or discard your receipt changes first.');return;}if(receiptFrame)receiptFrame.hidden=true;$('officeWork').classList.remove('officeReceiptTable');return previousHome(...args);};
 new MutationObserver(()=>{if(!$('auth').hidden&&receiptFrame){receiptFrame.remove();receiptFrame=null;}}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
}
