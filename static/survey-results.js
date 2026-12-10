// Read saved survey responses in OFFICE. Browsing never sends or retries email.
let officeSurveyResultsOpen;
if(officeMode){
 officeCards.push({section:'reports',action:'customer-surveys',title:'Customer surveys',description:'Read individual pickup and delivery surveys, customer comments and email delivery status.',icon:'◎',permission:'view_customer_surveys',keywords:'survey results responses feedback customer driver thank you comments'});
 const panel=document.createElement('section');panel.id='officeSurveyResults';panel.hidden=true;
 panel.innerHTML=`<p>Read completed Thrift Mart pickup and delivery surveys. Each response stays available here regardless of email delivery.</p>
 <div class="surveyResultFilters"><label>Responses received from<input type="date" id="surveyResultStart"></label><label>Through<input type="date" id="surveyResultEnd"></label><label>Service<select id="surveyResultType"><option value="">All pickups &amp; deliveries</option><option value="Pickup">Pickups only</option><option value="Delivery">Deliveries only</option></select></label><label>Customer or appointment<input type="search" id="surveyResultSearch" maxlength="120" placeholder="Search saved responses"></label><button type="button" id="surveyResultRun" class="primary">Show results</button></div>
 <p id="surveyResultStatus" role="status" aria-live="polite"></p><div id="surveyResultTable" class="surveyResultTable"></div>
 <div class="surveyResultPaging"><button type="button" id="surveyResultPrevious">Previous</button><span id="surveyResultCount"></span><button type="button" id="surveyResultNext">Next</button></div><p class="surveyResultNote">Dates and response times use Central time. Select View survey to see customer details, assigned drivers and every answer.</p>`;
 $('officeWork').append(panel);
 let generation=0,detailGeneration=0,offset=0,data=null,dialog=null;
 const stamp=seconds=>new Intl.DateTimeFormat('en-US',{dateStyle:'medium',timeStyle:'short',timeZone:'America/Chicago'}).format(new Date(seconds*1000));
 const mailStatus=value=>({sent:'Accepted by Gmail',queued:'Waiting to send',blocked:'Email connection needed',sending:'Sending',failed:'Failed',uncertain:'Delivery not confirmed'})[value]||value;
 function closeDetail(){detailGeneration++;if(dialog){dialog.close();dialog.remove();dialog=null;}}
 async function detail(id,button){
  const request=++detailGeneration,current=generation;button.disabled=true;
  try{
   const response=await api('customer-surveys/responses/'+encodeURIComponent(id));
   if(request!==detailGeneration||current!==generation||panel.hidden||!user)return;
   const pairs=rows=>'<dl>'+rows.map(([label,value])=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(String(value))+'</dd></div>').join('')+'</dl>';
   dialog=document.createElement('dialog');dialog.className='surveyResponseDialog';dialog.setAttribute('aria-labelledby','surveyResponseTitle');
   dialog.innerHTML='<header><div><p>THRIFT MART · CUSTOMER FEEDBACK</p><h2 id="surveyResponseTitle">Completed survey</h2></div><button type="button" data-survey-close aria-label="Close survey">Close</button></header><div class="surveyResponseBody"><section><h3>Customer &amp; appointment</h3>'+pairs(response.context)+'<p class="surveyResultNote">'+esc(response.note)+'</p></section><section><h3>Survey answers</h3>'+pairs(response.answers)+'</section><section class="surveyDelivery"><h3>Email delivery</h3><p>Gmail acceptance confirms the send request was accepted; it does not confirm inbox placement.</p>'+response.deliveries.map(row=>'<p><strong>'+esc(row.recipient)+'</strong><br>'+esc(mailStatus(row.status))+' · '+esc(stamp(row.updated))+(row.status==='sent'?'':('<br>'+esc(row.detail)))+'</p>').join('')+(response.deliveries.length?'':'<p>No email delivery record is available.</p>')+'</section></div>';
   document.body.append(dialog);dialog.querySelector('[data-survey-close]').onclick=closeDetail;
   dialog.addEventListener('cancel',event=>{event.preventDefault();closeDetail();});dialog.showModal();
  }catch(error){if(request===detailGeneration&&current===generation&&!panel.hidden)$('surveyResultStatus').textContent=error.message;}
  finally{if(button.isConnected)button.disabled=false;}
 }
 function render(){
  const headings=['Received (Central time)','Customer','Service','Assigned drivers','Overall','Follow-up','Action'];
  const cells=row=>[stamp(row.submitted),row.customer||'Not recorded',row.type,(row.drivers||[]).join(', ')||'Not recorded',row.overall+' / 5',row.followup==='yes'?'Requested':'No'];
  $('surveyResultTable').innerHTML=data.rows.length?'<table><thead><tr>'+headings.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+data.rows.map(row=>'<tr>'+cells(row).map((value,i)=>'<td data-label="'+esc(headings[i])+'"><span>'+esc(String(value))+'</span></td>').join('')+'<td data-label="Action"><button type="button" data-survey-view="'+esc(row.id)+'">View survey</button></td></tr>').join('')+'</tbody></table>':'<div class="surveyResultEmpty"><h3>No completed surveys in this view</h3><p>Try a wider date range, another service or a different customer search.</p></div>';
  $('surveyResultCount').textContent=data.total?`${offset+1}–${Math.min(offset+data.rows.length,data.total)} of ${data.total} responses`:'0 responses';
  $('surveyResultPrevious').disabled=!offset;$('surveyResultNext').disabled=offset+data.page_size>=data.total;
 }
 async function load(reset=true){
  if(reset)offset=0;const request=++generation;data=null;closeDetail();
  $('surveyResultRun').disabled=true;$('surveyResultPrevious').disabled=true;$('surveyResultNext').disabled=true;$('surveyResultTable').replaceChildren();$('surveyResultCount').textContent='';$('surveyResultStatus').textContent='Loading saved survey responses…';
  const params=new URLSearchParams({start:$('surveyResultStart').value,end:$('surveyResultEnd').value,type:$('surveyResultType').value,search:$('surveyResultSearch').value,offset:String(offset)});
  try{
   const result=await api('customer-surveys/responses?'+params);if(request!==generation||panel.hidden||!user)return;
   data=result;offset=result.filters.offset;
   // A changing result set may move the final page. Return to its first page.
   if(offset&&offset>=data.total){await load();return;}
   render();$('surveyResultStatus').textContent='Saved survey responses are up to date.';
  }catch(error){if(request===generation&&!panel.hidden)$('surveyResultStatus').textContent=error.message;}
  finally{if(request===generation)$('surveyResultRun').disabled=false;}
 }
 $('surveyResultRun').onclick=()=>load();
 panel.querySelector('.surveyResultFilters').addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();load();}});
 $('surveyResultPrevious').onclick=()=>{offset=Math.max(0,offset-50);load(false);};$('surveyResultNext').onclick=()=>{offset+=50;load(false);};
 $('surveyResultTable').onclick=event=>{const button=event.target.closest('[data-survey-view]');if(button)detail(button.dataset.surveyView,button);};
 officeSurveyResultsOpen=async function(){
  if(!can('view_customer_surveys')){posMessage('Customer survey results permission is required.');return;}
  officeOpsSettingsClose();$('officeTiles').hidden=true;$('officeWork').hidden=false;$('officeWork').classList.remove('officeReceiptTable');
  for(const child of $('officeWork').children)if(!['officeWorkTitle','officeBack'].includes(child.id)&&!child.contains($('officeWorkTitle')))child.hidden=true;
  $('officeWorkTitle').textContent='Customer surveys';panel.hidden=false;
  if(!$('surveyResultStart').value){const today=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());const start=new Date(today+'T12:00:00Z');start.setUTCDate(start.getUTCDate()-29);$('surveyResultStart').value=start.toISOString().slice(0,10);$('surveyResultEnd').value=today;}
  await load();
 };
 const previousAction=officeAction;officeAction=async function(action){
  if(!navigationAllowed()||unfinished())return;
  if(action!=='customer-surveys'){panel.hidden=true;generation++;closeDetail();}
  return previousAction(action);
 };
 new MutationObserver(()=>{if($('officeWork').hidden){panel.hidden=true;generation++;closeDetail();}}).observe($('officeWork'),{attributes:true,attributeFilter:['hidden']});
 new MutationObserver(()=>{if(!$('auth').hidden){panel.hidden=true;generation++;data=null;closeDetail();$('surveyResultTable').replaceChildren();$('surveyResultCount').textContent='';$('surveyResultStatus').textContent='';}}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
}
