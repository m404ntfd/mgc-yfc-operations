// One stationary mobile navigation bar, with the same controls as Time & Schedule.
(()=>{
 if(!['/','/mobile','/mobile/'].includes(location.pathname))return;
 const previousSync=workDockSync,previousClick=workDock.onclick;
 const menu=document.createElement('dialog');menu.id='opsMobilePages';
 menu.innerHTML='<div class="dialogTop"><h2>More</h2><button type="button" data-close aria-label="Close page choices">✕</button></div><div class="opsMobilePageChoices"></div><div class="actions"><button type="button" data-tools>Time & Schedule tools</button><button type="button" data-signout>Sign out</button></div>';
 document.body.append(menu);menu.querySelector('[data-close]').onclick=()=>menu.close();
 menu.querySelector('[data-tools]').onclick=()=>{menu.close();workOpen(false,'more');};
 menu.querySelector('[data-signout]').onclick=()=>{menu.close();$('opsBottomSignOut').click();};
 const pages=()=>window.opsAvailablePages?.()||[];
 const mobile=()=>isMobileView()&&!!user&&$('auth').hidden&&!workQuick;
 function sync(){
  previousSync();const active=mobile();document.body.classList.toggle('opsMobileNavigation',active);
  for(const button of workDock.querySelectorAll('button'))button.hidden=false;
  if(!active){menu.close();return;}
  const allowed=pages(),work=allowed.some(p=>p.id==='workforce'),messages=allowed.some(p=>p.id==='comms');
  workDock.hidden=false;workDock.setAttribute('aria-label','Mobile navigation');
  for(const button of workDock.querySelectorAll('[data-work-view="mine"],[data-work-view="requests"]'))button.hidden=!work;
  workDock.querySelector('[data-work-message]').hidden=!messages;
  workDock.querySelector('[data-work-view="home"]').hidden=!allowed.length;
  if(document.body.dataset.section!=='workforce'){
   for(const button of workDock.querySelectorAll('button'))button.setAttribute('aria-current',button.hasAttribute('data-work-message')&&document.body.dataset.section==='comms'?'page':'false');
  }
 }
 workDockSync=sync;window.syncOpsMobileDock=sync;
 workDock.onclick=event=>{
  if(!mobile())return previousClick(event);
  const button=event.target.closest('button');if(!button)return;
  if(button.dataset.workView==='more'){
   const choices=menu.querySelector('.opsMobilePageChoices');choices.replaceChildren();
   for(const page of pages()){
    const option=document.createElement('button');option.type='button';option.textContent=page.label;option.dataset.opsSection=page.id;
    option.setAttribute('aria-current',document.body.dataset.section===page.id?'page':'false');
    option.onclick=()=>{menu.close();storeSection(page.id);};choices.append(option);
   }
   menu.querySelector('[data-tools]').hidden=!pages().some(p=>p.id==='workforce');menu.showModal();return;
  }
  if(button.dataset.workView==='home'&&!pages().some(p=>p.id==='workforce')){
   const target=pages()[0];if(target)storeSection(target.id);return;
  }
  previousClick(event);
 };
 window.addEventListener('resize',sync);
 new MutationObserver(sync).observe($('auth'),{attributes:true,attributeFilter:['hidden']});
 new MutationObserver(sync).observe(document.documentElement,{attributes:true,attributeFilter:['data-mobile-view']});
 sync();
})();
