// Only handle opening the app. Never cache records, intercept API calls or replay a sale.
self.addEventListener('fetch',event=>{
 const req=event.request;
 if(req.method!=='GET'||req.mode!=='navigate'||!req.url.startsWith(self.registration.scope))return;
 event.respondWith(fetch(req).catch(()=>new Response(
  '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Operations unavailable</title>'+
  '<main style="font:18px/1.6 system-ui;padding:8vw;color:#19334a"><h1>Unable to connect</h1>'+
  '<p>Check your internet connection and try again. If the problem continues, contact your Operations administrator.</p>'+
  '<a href="'+self.registration.scope+'">Try again</a></main></html>',
  {status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}})));
});
