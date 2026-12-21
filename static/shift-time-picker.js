// Shared shift/appointment choices. Typed times keep their exact minutes.
(()=>{
 function create(form,appointment=false){
 if(!form)return {sync:()=>{}};
 const widgets=[],pad=value=>String(value).padStart(2,'0');
 for(const name of ['start','end']){
  const source=form.elements[name],title=name==='start'?'Start':'End',oldLabel=source.closest('label');
  const field=document.createElement('fieldset');field.className='workDateTime'+(appointment?' appointmentDateTime':'');field.dataset.shiftTime=name;
  field.innerHTML=`<legend>${title}</legend><div class="workDateTimeInputs">
   <label>Date<input type="date" data-time-date aria-label="${title} date" required></label>
   <label>Hour<input type="number" min="1" max="12" step="1" inputmode="numeric" data-time-hour aria-label="${title} hour" required></label>
   <label>Minutes<input type="number" min="0" max="59" step="1" inputmode="numeric" data-time-minute aria-label="${title} minutes" required></label>
   <label>AM / PM<select data-time-period aria-label="${title} AM or PM"><option>AM</option><option>PM</option></select></label>
  </div><div class="workTimeChoices">
   <div class="workTimeColumns"><div><strong>Hour</strong><div class="workTimeWheel" data-hour-choices role="group" aria-label="${title} hour choices"></div></div>
   <div><strong>Minutes</strong><div class="workTimeWheel" data-minute-choices role="group" aria-label="${title} minute choices"></div></div>
   <div><strong>AM / PM</strong><div class="workTimeWheel" data-period-choices role="group" aria-label="${title} AM or PM choices"></div></div></div>
  </div><small class="workTypedMinutes" data-typed-minutes hidden></small>`;
  if(appointment){
   const index=originalFields.indexOf(oldLabel);if(index>=0)originalFields[index]=field;
   if(name==='start'){field.querySelector('legend').replaceChildren(oldLabel.querySelector('#startLabel'));}
   else field.querySelector('legend').textContent='End *';
  }
  oldLabel.replaceWith(field);source.hidden=true;source.required=false;source.step='any';field.append(source);
  const date=field.querySelector('[data-time-date]'),hour=field.querySelector('[data-time-hour]'),minute=field.querySelector('[data-time-minute]'),period=field.querySelector('[data-time-period]'),choices=field.querySelector('.workTimeChoices');
  const wheels=[];
  function setTyping(typing){
   field.classList.toggle('typingTime',typing);
   choices.hidden=typing;
   mode.textContent=typing?'Choose time':'Type time';
   mode.setAttribute('aria-label',mode.textContent+' for '+name);
   reflect();
  }
  const bar=document.createElement('div');bar.className='workTimeBar';
  const current=document.createElement('strong');current.setAttribute('aria-live','polite');
  const mode=document.createElement('button');mode.type='button';mode.dataset.timeMode='';
  bar.append(current,mode);field.querySelector('.workDateTimeInputs').after(bar);
  mode.onclick=()=>{
   if(choices.hidden){
    for(const input of [hour,minute])if(!input.reportValidity())return;
    setTyping(false);
   }else{setTyping(true);hour.focus();hour.select();}
  };
  new ResizeObserver(scrollSelected).observe(choices);
  function reflect(){
   for(const [input,buttons]of wheels){
    const selected=buttons.find(button=>input.value!==''&&(input.type==='number'?Number(input.value)===Number(button.dataset.timeValue):input.value===button.dataset.timeValue));
    for(const button of buttons){button.setAttribute('aria-pressed',String(button===selected));button.tabIndex=button===(selected||buttons[0])?0:-1;}
   }
   const exact=minute.value!==''&&minute.validity.valid&&Number(minute.value)%15!==0;
   const hint=field.querySelector('[data-typed-minutes]');hint.hidden=!exact;hint.textContent=exact?'Typed minutes: '+pad(minute.value)+' — kept exactly as entered.':'';
   current.textContent=[hour,minute].every(i=>i.value!==''&&i.validity.valid)?pad(hour.value)+':'+pad(minute.value)+' '+period.value:'Enter a valid time';
   if(!choices.hidden)scrollSelected();
  }
  function scrollSelected(){for(const group of field.querySelectorAll('.workTimeWheel')){const selected=group.querySelector('[aria-pressed=true]');if(selected)group.scrollTop=selected.offsetTop-(group.clientHeight-selected.offsetHeight)/2;}}
  function compose(){
   source.value=[date,hour,minute].every(input=>input.value!==''&&input.validity.valid)?date.value+'T'+pad(Number(hour.value)%12+(period.value==='PM'?12:0))+':'+pad(Number(minute.value)):'';
   reflect();
  }
  for(const input of [date,hour,minute,period]){input.addEventListener('input',compose);input.addEventListener('change',compose);}
  function wheel(input,values,selector){
   const group=field.querySelector(selector),buttons=[];
   for(const value of values){
    const button=document.createElement('button');button.type='button';button.textContent=typeof value==='number'?pad(value):value;button.dataset.timeValue=String(value);
    const pick=()=>{input.value=typeof value==='number'?pad(value):value;input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));};
    button.onclick=pick;
    button.onkeydown=event=>{
     if(!['ArrowUp','ArrowDown','Home','End'].includes(event.key))return;event.preventDefault();
     const index=buttons.indexOf(button),next=event.key==='Home'?0:event.key==='End'?buttons.length-1:Math.max(0,Math.min(buttons.length-1,index+(event.key==='ArrowDown'?1:-1)));
     buttons[next].focus();buttons[next].click();
    };
    buttons.push(button);group.append(button);
   }
   wheels.push([input,buttons]);
  }
  wheel(hour,Array.from({length:12},(_,i)=>i+1),'[data-hour-choices]');wheel(minute,[0,15,30,45],'[data-minute-choices]');wheel(period,['AM','PM'],'[data-period-choices]');
  function sync(){
   const required=appointment?!!user?.can_create:true;
   field.hidden=source.disabled;
   for(const input of [date,hour,minute,period]){input.disabled=source.disabled;input.required=required&&!source.disabled;}
   source.required=false;
   const match=source.value.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/),hours=match?Number(match[2]):name==='start'?9:17;
   date.value=match?.[1]||'';hour.value=pad(hours%12||12);minute.value=match?.[3]||'00';period.value=hours>=12?'PM':'AM';setTyping(false);
  }
  source.addEventListener('input',sync);source.addEventListener('change',sync);widgets.push(sync);sync();
 }
 const controller={sync:()=>widgets.forEach(sync=>sync())};
 form.addEventListener('reset',()=>queueMicrotask(()=>controller.sync()));
 return controller;
 }
 window.WorkShiftTime=create(document.getElementById('workShiftForm'));
 window.AppointmentTime=create(document.getElementById('jobForm'),true);
})();
