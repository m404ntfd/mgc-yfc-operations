// Native OFFICE website reports. Only aggregate counts and submission metadata.
let officeWebsiteActivityOpen;
if(officeMode){
 officeCards.push({section:'websites',action:'website-activity',title:'Website Activity',description:'Page views and confirmed form submissions across Coast YFC, Thrift Mart, and Binopoly.',icon:'◎',permission:'view_website_activity',keywords:'website traffic visits pages forms entries analytics'});
 const panel=document.createElement('section');panel.id='websiteActivity';panel.hidden=true;
 panel.innerHTML=`<div class="websiteActivityHeading"><div><p>See which pages are visited and where forms are submitted.</p></div><button type="button" id="websiteExport">Save counts (CSV)</button></div>
 <div class="websiteFilters"><label>From<input type="date" id="websiteStart"></label><label>Through<input type="date" id="websiteEnd"></label><label>Website<select id="websiteSite"><option value="">All websites</option><option value="coast">Coast YFC</option><option value="thrift">Thrift Mart</option><option value="binopoly">Binopoly</option></select></label><label>Page<select id="websitePage"><option value="">All pages</option></select></label><label>Form<select id="websiteForm"><option value="">All forms</option></select></label><button type="button" id="websiteRun" class="primary">Run report</button></div>
 <p id="websiteReportStatus" role="status" aria-live="polite"></p><div id="websiteReportResults" hidden>
 <div class="websiteMetrics"><article><span>Page views</span><strong id="websiteViews">0</strong><small>Each recorded page load or page navigation</small></article><article><span>Form submissions</span><strong id="websiteSubmissions">0</strong><small>Confirmed by the form service</small></article><article><span>Pages visited</span><strong id="websitePages">0</strong><small>Pages with a recorded view in this period</small></article></div>
 <div id="websiteSiteSummary" class="websiteSiteSummary"></div>
 <div class="websiteTabs" role="tablist" aria-label="Website reports"><button type="button" role="tab" aria-selected="true" data-website-tab="pages">Pages</button><button type="button" role="tab" aria-selected="false" data-website-tab="forms">Forms</button><button type="button" role="tab" aria-selected="false" data-website-tab="submissions">Submission list</button></div>
 <div id="websiteTable" class="websiteTable"></div><div id="websitePagination"><button type="button" id="websitePrevious">Previous</button><span id="websitePageStatus"></span><button type="button" id="websiteNext">Next</button></div>
 <section class="websiteTrend"><h3>Daily activity</h3><p>Page views <i class="websiteLegendViews" aria-hidden="true"></i> &nbsp; Form submissions <i class="websiteLegendForms" aria-hidden="true"></i></p><div id="websiteDaily"></div></section>
 <p id="websiteCoverage" class="websiteCoverage"></p><p class="websiteCoverage">Page views are not unique people. Blocked tracking and automated visits can affect counts. Forms completed on outside services are not included. Submission records include only the site, page, form, reference, and time; answers and contact details stay in their existing systems.</p></div>`;
 $('officeWork').append(panel);
 let data=null,tab='pages',offset=0,generation=0,catalog=null;
 const count=n=>Number(n||0).toLocaleString();
 const siteName=id=>({coast:'Coast YFC',thrift:'Thrift Mart',binopoly:'Binopoly'})[id]||id;
 const formName=id=>({pickup:'Donation pickup request',speaker:'Speaker request',contact:'Contact our team',print:'Print Shop inquiry',employment:'Employment application'})[id]||id;
 const dateLabel=value=>new Intl.DateTimeFormat('en-US',{dateStyle:'medium',timeStyle:'short',timeZone:'America/Chicago'}).format(new Date(Number(value)));
 const dayLabel=day=>new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'}).format(new Date(day+'T12:00:00Z'));
 function selectOptions(){
  if(!catalog)return;const site=$('websiteSite').value,selected=$('websitePage').value;
  const pages=catalog.pages.filter(p=>!site||p.site===site),unique=new Map(pages.map(p=>[p.path,p.label]));
  $('websitePage').innerHTML='<option value="">All pages</option>'+[...unique].map(([path,label])=>`<option value="${esc(path)}">${esc(label)} · ${esc(path)}</option>`).join('');
  if(unique.has(selected))$('websitePage').value=selected;
  const form=$('websiteForm').value;$('websiteForm').innerHTML='<option value="">All forms</option>'+catalog.forms.map(f=>`<option value="${esc(f)}">${esc(formName(f))}</option>`).join('');$('websiteForm').value=form;
 }
 function renderTable(){
  if(!data)return;const rows=data[tab]||[];
  const headings=tab==='pages'?['Website','Page','Page views','Form submissions']:tab==='forms'?['Website','Page','Form','Submissions']:['Submitted (Central time)','Website','Page','Form','Reference'];
  const cells=row=>tab==='pages'?[siteName(row.site),row.page,count(row.views),count(row.submissions)]:tab==='forms'?[siteName(row.site),row.page,formName(row.form),count(row.submissions)]:[dateLabel(row.created),siteName(row.site),row.page,formName(row.form),row.reference];
  $('websiteTable').innerHTML=rows.length?`<table><thead><tr>${headings.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+cells(row).map((cell,i)=>'<td data-label="'+esc(headings[i])+'"><span>'+esc(String(cell))+'</span></td>').join('')+'</tr>').join('')}</tbody></table>`:'<div class="websiteEmpty">No '+(tab==='pages'?'page activity':tab==='forms'?'form submissions':'submission records')+' matches these filters.</div>';
  $('websitePagination').hidden=tab!=='submissions';$('websitePrevious').disabled=!offset;$('websiteNext').disabled=offset+50>=data.submission_count;
  $('websitePageStatus').textContent=data.submission_count?`${offset+1}–${Math.min(offset+50,data.submission_count)} of ${count(data.submission_count)}`:'0 submissions';
  panel.querySelectorAll('[data-website-tab]').forEach(b=>{b.setAttribute('aria-selected',String(b.dataset.websiteTab===tab));});
 }
 async function loadReport(reset=true){
  if(reset)offset=0;const run=++generation;
  $('websiteRun').disabled=true;$('websiteExport').disabled=true;$('websiteReportResults').hidden=true;$('websiteReportStatus').textContent='Loading website activity…';
  const params=new URLSearchParams({start:$('websiteStart').value,end:$('websiteEnd').value,site:$('websiteSite').value,page:$('websitePage').value,form:$('websiteForm').value,offset:String(offset)});
  try{
   const result=await api('website-activity/report?'+params);if(run!==generation||panel.hidden)return;data=result;catalog=data.catalog;selectOptions();
   $('websiteViews').textContent=count(data.totals.views);$('websiteSubmissions').textContent=count(data.totals.submissions);$('websitePages').textContent=count(data.totals.pages);
   $('websiteSiteSummary').innerHTML=data.sites.map(s=>`<article><h3>${esc(siteName(s.site))}</h3><p><strong>${count(s.views)}</strong> page views &nbsp; <strong>${count(s.submissions)}</strong> submissions</p></article>`).join('');
   const max=Math.max(1,...data.daily.map(d=>Math.max(d.views,d.submissions)));
   $('websiteDaily').innerHTML=data.daily.length?data.daily.map(d=>`<div class="websiteDay"><span>${esc(dayLabel(d.day))}</span><div><i data-percent="${Math.max(0,d.views/max*100)}" class="websiteViewsBar"></i><i data-percent="${Math.max(0,d.submissions/max*100)}" class="websiteFormsBar"></i></div><span>${count(d.views)} / ${count(d.submissions)}</span></div>`).join(''):'<p>No activity recorded in this period.</p>';
   $('websiteDaily').querySelectorAll('[data-percent]').forEach(bar=>{bar.style.width=bar.dataset.percent+'%';});
   $('websiteCoverage').textContent=(data.tracking_since?'Recording since '+dateLabel(data.tracking_since)+'. ':'')+'Earlier tracking data is not imported. Filters and timestamps use Central time. Form filters limit submission counts; page-view counts still cover the selected site and page.';
   renderTable();$('websiteReportResults').hidden=false;$('websiteReportStatus').textContent='Report updated.';$('websiteExport').disabled=false;
  }catch(error){if(run===generation&&!panel.hidden){data=null;$('websiteReportStatus').textContent=error.message;}}
  finally{if(run===generation)$('websiteRun').disabled=false;}
 }
 $('websiteRun').onclick=()=>loadReport();$('websiteSite').onchange=selectOptions;
 panel.querySelector('.websiteFilters').addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();loadReport();}});
 panel.querySelector('.websiteTabs').onclick=event=>{const button=event.target.closest('[data-website-tab]');if(button){tab=button.dataset.websiteTab;renderTable();}};
 $('websitePrevious').onclick=()=>{offset=Math.max(0,offset-50);loadReport(false);};$('websiteNext').onclick=()=>{offset+=50;loadReport(false);};
 $('websiteExport').onclick=()=>{
  if(!data)return;const rows=[['Website','Page','Page views','Form submissions'],...data.pages.map(r=>[siteName(r.site),r.page,r.views,r.submissions]),[],['Website','Page','Form','Submissions'],...data.forms.map(r=>[siteName(r.site),r.page,formName(r.form),r.submissions])];
  const csv=rows.map(r=>r.map(value=>'"'+String(value).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob(['\uFEFF'+csv],{type:'text/csv;charset=utf-8'})),link=document.createElement('a');link.href=url;link.download='website-activity-'+data.filters.start+'-'+data.filters.end+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
 officeWebsiteActivityOpen=async function(){
  if(!can('view_website_activity')){posMessage('Website activity permission is required.');return;}
  officeOpsSettingsClose();$('officeTiles').hidden=true;$('officeWork').hidden=false;$('officeWork').classList.remove('officeReceiptTable');
  for(const child of $('officeWork').children)if(!['officeWorkTitle','officeBack'].includes(child.id)&&!child.contains($('officeWorkTitle')))child.hidden=true;
  $('officeWorkTitle').textContent='Website Activity';panel.hidden=false;
  if(!$('websiteStart').value){const end=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());const start=new Date(end+'T12:00:00Z');start.setUTCDate(start.getUTCDate()-29);$('websiteStart').value=start.toISOString().slice(0,10);$('websiteEnd').value=end;}
  await loadReport();
 };
 const previousAction=officeAction;officeAction=async function(action){
  if(!navigationAllowed()||unfinished())return;
  if(action!=='website-activity'){panel.hidden=true;generation++;}
  return previousAction(action);
 };
 new MutationObserver(()=>{if($('officeWork').hidden){panel.hidden=true;generation++;}}).observe($('officeWork'),{attributes:true,attributeFilter:['hidden']});
 new MutationObserver(()=>{if(!$('auth').hidden){
  panel.hidden=true;generation++;data=null;$('websiteReportResults').hidden=true;$('websiteExport').disabled=true;
  for(const id of ['websiteTable','websiteSiteSummary','websiteDaily','websiteCoverage','websiteReportStatus','websitePageStatus'])$(id).textContent='';
  for(const id of ['websiteViews','websiteSubmissions','websitePages'])$(id).textContent='0';
 }}).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
}
