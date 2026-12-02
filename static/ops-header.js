// Keep the existing page buttons and their permission checks in a persistent row.
(()=>{
 const header=document.querySelector('body>header'),trigger=$('storeMenuButton');
 const navigation=document.createElement('div');navigation.className='opsNavigation';
 const panels=document.createElement('nav');panels.id='opsPanelNav';panels.setAttribute('aria-label','Operations pages');
 panels.append(...$('storeMenu').querySelectorAll(':scope > button'));
 navigation.append(panels,headerMenu);header.append(navigation);header.classList.add('opsHeader');
 trigger.hidden=true;
 trigger.onclick=()=>{headerMenu.open=false;panels.querySelector('button:not([hidden])')?.focus();};
 const separator=document.createElement('span');separator.className='opsPageSeparator';separator.textContent=' - ';
 operationsTitle.querySelector('span').append(separator,$('currentSection'));
 const luminance=rgb=>rgb.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
 const greens=['#5af542','#11633a','#c7ffbb','#002008'];
 function sync(){
  const section=document.body.dataset.section;
  navigation.hidden=!user||!$('receiptUpload').hidden;
  for(const button of panels.children){
   if(button.id===section+'Section')button.setAttribute('aria-current','page');
   else button.removeAttribute('aria-current');
  }
  $('commsSection').classList.toggle('commHasUnread',trigger.classList.contains('commHasUnread'));
  // Keep the green title readable against account-selected and glass headers.
  const rgba=(getComputedStyle(header).backgroundColor.match(/[\d.]+/g)||[]).map(Number);
  const alpha=rgba[3]??1,bg=luminance(rgba.slice(0,3).map(v=>v*alpha+255*(1-alpha)));
  const contrast=hex=>{const fg=luminance([1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)));return (Math.max(bg,fg)+.05)/(Math.min(bg,fg)+.05);};
  const green=greens.find(color=>contrast(color)>=4.5)||[...greens].sort((a,b)=>contrast(b)-contrast(a))[0];
  if(header.style.getPropertyValue('--ops-heading-green')!==green)header.style.setProperty('--ops-heading-green',green);
 }
 const observer=new MutationObserver(sync);
 observer.observe(document.body,{attributes:true,attributeFilter:['data-section','data-retail-theme','class']});
 observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme','data-mobile-view']});
 observer.observe(header,{attributes:true,attributeFilter:['style']});
 observer.observe(trigger,{attributes:true,attributeFilter:['class']});
 observer.observe($('receiptUpload'),{attributes:true,attributeFilter:['hidden']});
 sync();
})();
