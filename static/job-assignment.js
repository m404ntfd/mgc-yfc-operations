// Shared dropdown controls for OFFICE and the Operations employee editor.
function workJobAssignmentFields(data){
 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const assigned=new Set(data.assignment.jobs),options=data.job_options||data.assignment.jobs.map(name=>({name,active:true}));
 return `<fieldset class="workJobPicker"><legend>Assigned jobs</legend><details><summary>Select jobs <span data-job-count></span></summary><div class="workJobOptions">${options.map((job,i)=>`<label><input type="checkbox" name="assigned_job_${i}" data-work-job value="${escape(job.name)}" ${assigned.has(job.name)?'checked':''}><span>${escape(job.name)}${job.active?'':' (removed — existing assignment)'}</span></label>`).join('')||'<p>No jobs are configured. Add a job in OFFICE → Store Ops Settings → Jobs.</p>'}</div></details><p class="opsHint" data-job-selection></p></fieldset><label>Primary job<select name="primary_job"><option value="">No jobs assigned</option>${options.map(job=>`<option value="${escape(job.name)}">${escape(job.name)}${job.active?'':' (removed)'}</option>`).join('')}</select></label>`;
}
function workSelectedJobs(form){return [...form.querySelectorAll('[data-work-job]:checked')].map(e=>e.value);}
function workJobAssignmentBind(form,data){
 form.elements.primary_job.value=data.assignment.primary_job;
 function sync(){
  const jobs=workSelectedJobs(form),primary=form.elements.primary_job;
  for(const option of primary.options)option.disabled=option.value?!jobs.includes(option.value):!!jobs.length;
  if(!jobs.includes(primary.value))primary.value=jobs[0]||'';
  form.querySelector('[data-job-count]').textContent=`· ${jobs.length} selected`;
  form.querySelector('[data-job-selection]').textContent=jobs.length?jobs.join(', '):'No jobs assigned.';
 }
 if(form.workJobSync){form.removeEventListener('input',form.workJobSync);form.removeEventListener('change',form.workJobSync);}
 form.workJobSync=sync;form.addEventListener('input',sync);form.addEventListener('change',sync);sync();
}
