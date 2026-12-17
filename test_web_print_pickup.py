import urllib.request, urllib.error, uuid, json, io, base64
from PIL import Image
import test_thrift_retail as thrift

class Pickup(thrift.ThriftTests):
 def test_web_pickup(self):
  buf=io.BytesIO()
  Image.new('RGB',(20,20),'blue').save(buf,'JPEG')
  art=base64.b64encode(buf.getvalue()).decode()
  shirt=dict(color='Blue',sizes=['M','L'],category='Custom',image='data:image/jpeg;base64,'+art,listed=True,print_prices=dict(both=2000))
  product=self.product('Test tee',rules=dict(store_id='print-shop',shirt=shirt))
  origin='https://yfcprintshop.coastyfc.com'
  def post(data,site=origin):
   req=urllib.request.Request(f'http://127.0.0.1:{self.f.port}/api/print-shop/pickup',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':site})
   try:
    with urllib.request.urlopen(req) as res:
     self.assertEqual(res.headers.get('Access-Control-Allow-Origin'),origin)
     return res.status,json.load(res)
   except urllib.error.HTTPError as err:
    with err:return err.code,json.load(err)
  line=dict(size='M',qty=2,cents=4000)
  item=dict(id=product['id'],color='Blue',side='both',art=[art],lines=[line])
  data=dict(name='Demo',phone='2285550100',key=str(uuid.uuid4()),cart=[item])
  self.assertEqual(post(data,'https://example.com')[0],403)
  self.assertEqual(post(dict(data,cart=[dict(item,art=['bad'])]))[0],400)
  self.assertEqual(post(dict(data,cart=[dict(item,lines=[dict(line,cents=1)])]))[0],409)
  import server
  with server.connect() as c:
   account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Admin'").fetchone()[0]
   c.execute("INSERT OR REPLACE INTO office_user_details VALUES(?,1,?)",(account,json.dumps(dict(phone='2285550101'))))
   server.staff_alert_preferences(c,account,dict(phone='+12285550101',topics=['website']))
  result=post(data)
  self.assertEqual(result,(200,{'reference':'W1'}))
  self.assertEqual(post(data),result)
  self.assertEqual(post(dict(data,name='changed'))[0],409)
  with server.connect() as c:
   queued=c.execute("SELECT topic,source,status FROM staff_text_outbox").fetchall()
   self.assertEqual(list(map(tuple,queued)),[('website','pickup:1','queued')])
  ticket,=self.f.call('print-orders')[1]['orders']
  self.assertEqual(ticket['id'],'W1')
  self.assertNotIn('phone',ticket)
  self.assertEqual(self.f.call('pos/shirt-orders')[1]['orders'],[])
  def details(**kw):return self.f.call('print-orders/detail',dict(request=1,**kw))[1]
  self.assertEqual(details()['name'],'Demo')
  self.assertEqual(details(art=1)['content'],art)
  self.assertEqual(self.f.call('print-orders',dict(request=1,stage=2,revision=0))[0],400)
  for rev,stage in enumerate([4,0,1,2,3]):
   result=self.f.call('print-orders',dict(request=1,stage=stage,revision=rev))
   self.assertEqual(result[0],200,result)
  self.assertEqual(self.f.call('print-orders')[1]['orders'],[])
  self.assertEqual(self.f.call('print-orders?history=1')[1]['orders'][0]['stage'],3)
  from test_ui_helpers import clock_in_test_user
  clerk=clock_in_test_user(self.f.call,'Employee')
  self.assertEqual(self.f.call('print-orders/detail',dict(request=1),clerk)[0],403)
