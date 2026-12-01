// Reuse the Operations receipt workspace and its server-enforced permissions.
if(officeMode){
 officeCards.push({section:'accounting',title:'Receipts & Accounting',description:'Review submitted receipts, reimbursement requests and attachments. Save copies or print for your records.',icon:'▤',action:'receipt-accounting',permission:'view_all_receipts',keywords:'expense reimbursement accounting employee receipts download save print'});
 let receiptFrame=null;
 const fitReceipts=()=>{if(receiptFrame&&!receiptFrame.hidden)receiptFrame.style.height=Math.max(360,innerHeight-receiptFrame.getBoundingClientRect().top-42)+'px';};
 window.addEventListener('resize',fitReceipts);
 const previousUnfinished=unfinished;
 unfinished=function(){return previousUnfinished()||!!receiptFrame?.contentWindow?.hasUnfinishedWork?.();};
 const previousAction=officeAction;
 officeAction=async function(action){
  if(action!=='receipt-accounting'){
   if(receiptFrame&&!receiptFrame.hidden&&unfinished()){posMessage('Save or discard your receipt changes first.');return;}
   if(receiptFrame)receiptFrame.hidden=true;
   return previousAction(action);
  }
  if(!can('view_all_receipts')){posMessage('Ask an administrator for permission to view all users’ receipts.');return;}
  if(!navigationAllowed()||unfinished())return;
  $('officeTiles').hidden=true;$('officeWork').hidden=false;
  for(const id of ['officeForms','officeCatalog','officeUsers','retailEditor','flowOffice','officeExpansion'])if($(id))$(id).hidden=true;
  if(typeof officeTimeFrame!=='undefined'&&officeTimeFrame)officeTimeFrame.hidden=true;
  if(typeof officeSecurityFrame!=='undefined'&&officeSecurityFrame)officeSecurityFrame.hidden=true;
  $('officeWorkTitle').textContent='Receipts & Accounting';
  if(!receiptFrame){receiptFrame=document.createElement('iframe');receiptFrame.id='officeReceiptsFrame';receiptFrame.title='Receipts & Accounting';receiptFrame.src='/office-receipts';$('officeWork').append(receiptFrame);}
  receiptFrame.hidden=false;requestAnimationFrame(fitReceipts);
 };
 const previousHome=officeHome;
 officeHome=function(...args){if(receiptFrame&&!receiptFrame.hidden&&unfinished()){posMessage('Save or discard your receipt changes first.');return;}if(receiptFrame)receiptFrame.hidden=true;return previousHome(...args);};
 new MutationObserver(()=>{if(!$('auth').hidden&&receiptFrame){receiptFrame.remove();receiptFrame=null;}}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
}
