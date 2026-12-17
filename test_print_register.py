import test_thrift_retail as thrift
import datetime as dt,io,base64
from urllib.parse import urlencode
from PIL import Image

class Cross(thrift.ThriftTests):
 def test_mixed(self):
  store=self.f.call('pos/stores')[1]['stores'][2]
  self.ok('store-save',**dict(store,tax_bps=700,confirmed=True))
  buf=io.BytesIO()
  Image.new('RGB',(20,20),'blue').save(buf,'JPEG')
  shirt=dict(color='Blue',sizes=['M','L'],category='Custom',image='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode(),listed=False,print_prices=dict(both=2000))
  p=self.product('Shirt',rules=dict(store_id='print-shop',shirt=shirt))
  self.assertEqual(self.f.call('pos/overview')[1]['shirts'][0]['id'],p['id'])
  cart=self.add(self.cart(),p,choices=dict(size='M',print='both'))
  cart=self.add(cart,self.product())
  self.assertEqual(cart['total'],3240)
  def board(path='print-orders'):
   code,d=self.f.call(path)
   self.assertEqual(code,200,d)
   return d['orders']
  self.assertFalse(board())
  sale=self.sell(cart)
  ticket,=board()
  self.assertEqual(board('pos/shirt-orders'),[ticket])
  self.assertEqual(len(ticket['items']),1)
  now=dt.datetime.now(dt.timezone.utc)
  q=urlencode({'start':(now-dt.timedelta(days=1)).isoformat(),'end':(now+dt.timedelta(days=1)).isoformat()})
  def report(store):
   return self.f.call('pos/sale-report?'+q+'&store_id='+store)[1]['totals']
  for store,cash,tax in [('print-shop',2140,140),('thrift-mart',1100,100),('',3240,240)]:
   r=report(store)
   self.assertEqual((r['cash'],r['tax']),(cash,tax))
  move=dict(id=ticket['id'],stage=1,returns=0,revision=0)
  result=self.f.call('print-orders',move)
  self.assertEqual(result[0],200,result)
  self.assertEqual(self.f.call('print-orders',move)[0],409)
  self.refund(sale)
  self.assertEqual(board()[0]['items'][0]['quantity'],0)
  self.assertEqual(report('print-shop')['net_cash'],0)
  self.assertEqual(report('thrift-mart')['cash'],1100)
  self.assertEqual(report('print-shop')['net_tax'],0)
  self.assertEqual(self.f.call('print-orders',dict(move,stage=2,revision=1,returns=1))[0],400)
  self.assertEqual(self.f.call('print-orders',dict(move,stage=3,revision=1,returns=1))[0],200)
  self.assertFalse(board())
  self.assertEqual(board('print-orders?history=1')[0]['stage'],3)
  from test_ui_helpers import clock_in_test_user
  clerk=clock_in_test_user(self.f.call,'Employee')
  self.assertEqual(self.f.call('print-orders',client=clerk)[0],403)
  self.assertEqual(self.f.call('print-orders',move,clerk)[0],403)
