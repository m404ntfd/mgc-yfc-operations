// Static guides only. Never include a signed-in user's records or server settings.
function officeManuals(){
 const {version,guides,changes}=__YFC_GUIDES__;
 const d=document.createElement('dialog');
 d.id='suiteManuals';d.setAttribute('aria-labelledby','guideTitle');
 d.innerHTML='<div class="guideTop"><h2 id="guideTitle">Application manuals</h2><button type="button">Close</button></div><small>CoastYouth Retail &bull; Suite '+esc(version)+'</small><label>Application<select></select></label><div class="guideActions"><button type="button" class="primary">Download PDF</button><a>Share by email</a></div><p role="status"></p><article></article>';
 const select=d.querySelector('select'),article=d.querySelector('article'),link=d.querySelector('a'),note=d.querySelector('[role=status]');
 guides.forEach(([name],i)=>select.add(new Option(name,i)));
 function show(){
  const [name,...lines]=guides[select.selectedIndex],title=name+' | '+version;
  const text=[title,...lines.map((x,i)=>i%2?x:'\n'+x)].join('\n');
  article.innerHTML='<h3>'+esc(name)+'</h3>'+lines.map((x,i)=>i%2?'<p>'+esc(x)+'</p>':'<h4>'+esc(x)+'</h4>').join('')+
    (changes.length?'<details><summary>Suite updates in '+esc(version)+'</summary><ul>'+changes.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></details>':'');
  link.href='mailto:?subject='+encodeURIComponent('YFC manual - '+title)+'&body='+encodeURIComponent(text);
  note.textContent='Email opens a draft with the guide in the message. You choose the recipient and send.';
  link.onclick=()=>{note.textContent='If your mail app did not open, download the PDF and attach it to an email.'};
  d.querySelector('.primary').onclick=()=>{
   const a=document.createElement('a');
   a.href=URL.createObjectURL(guidePDF(name,version,lines));
   a.download='YFC-'+name.replace(/[^a-z0-9]+/gi,'-')+'-'+version+'.pdf';
   a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
  };
  d.scrollTop=0;
 }
 select.onchange=show;
 d.querySelector('button').onclick=()=>d.close();
 d.onclose=()=>d.remove();
 document.body.append(d);show();d.showModal();
}

// One printable US Letter sheet. Guide source is ASCII, so PDF byte offsets are exact.
function guidePDF(name,version,lines){
 let stream='0.69 0.10 0.15 rg 0 777 612 15 re f\n',y=742;
 function line(s,size=11,bold=false){
  stream+='BT /'+(bold?'B':'R')+' '+size+' Tf 0.08 0.17 0.26 rg 48 '+y+' Td ('+s.replace(/[\\()]/g,'\\$&')+') Tj ET\n';
  y-=size+6;
 }
 line('COASTYOUTH RETAIL    /    APPLICATION MANUAL                                     '+version,10,true);
 y-=12;line(name,22,true);
 lines.forEach((s,i)=>{
  if(i%2===0){y-=16;line(s,14,true);return}
  let row='';
  for(const word of s.split(' ')){
   if(row.length+word.length>84){line(row);row=''}
   row+=(row?' ':'')+word;
  }
  line(row);
 });
 y=38;line('Youth for Christ    /    For current instructions, see Application manuals in OFFICE.',10);
 const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
  '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /R 4 0 R /B 5 0 R >> >> /Contents 6 0 R >>',
  ...['Helvetica','Helvetica-Bold'].map(f=>'<< /Type /Font /Subtype /Type1 /Encoding /WinAnsiEncoding /BaseFont /'+f+' >>'),
  '<< /Length '+stream.length+' >>'+'\nstream\n'+stream+'endstream'];
 let pdf='%PDF-1.4\n',xref='xref\n0 7\n0000000000 65535 f \n';
 objects.forEach((o,i)=>{xref+=String(pdf.length).padStart(10,'0')+' 00000 n \n';pdf+=(i+1)+' 0 obj\n'+o+'\nendobj\n'});
 return new Blob([pdf+xref+'trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n'+pdf.length+'\n%%EOF\n'],{type:'application/pdf'});
}
