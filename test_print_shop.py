import urllib.request,json
import test_retail_workflows as workflows

class Shirts(workflows.WorkflowTests):
 def test_catalog(self):
  def catalog():
   with urllib.request.urlopen(f'http://127.0.0.1:{self.f.port}/api/print-shop/catalog') as response:
    return json.load(response)['products']
  self.assertEqual(self.f.call('pos/stores')[1]['stores'][2]['name'],'The Print Shop')
  self.product('Not published')
  import io,base64
  from PIL import Image
  buf=io.BytesIO()
  Image.new('RGB',(20,20),'blue').save(buf,'JPEG')
  photo='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
  shirt=dict(color='Blue',sizes=['M','L'],category='Custom',image=photo,listed=True)
  rules=dict(store_id='print-shop',shirt=shirt)
  local=self.product('Counter only',rules=dict(rules,shirt=dict(shirt,listed=False,image='',print_prices=dict(front=1250))))
  saved=next(v for v in self.f.call('pos/catalog-config')[1]['products'] if v['id']==local['id'])
  self.assertEqual(saved['rules']['shirt']['print_prices'],dict(front=1250))
  self.assertEqual(saved['rules']['shirt']['sizes'],['M','L'])
  self.assertEqual(self.post('product-save',name='Missing photo',category='Retail',price=1000,taxable=True,rules=dict(rules,shirt=dict(shirt,image='')))[0],400)
  self.product('Hidden',rules=dict(rules,shirt=dict(shirt,listed=False)))
  self.product('Inactive',rules=dict(rules,active=False))
  self.product('Future',rules=dict(rules,available_from='2099-01-01T00:00:00Z'))
  self.assertEqual(catalog(),[])
  p=self.product('Faith',rules=rules)
  self.assertEqual(catalog(),[dict(id=p['id'],name='Faith',price=1000,print_prices=dict(front=1000,back=1000,both=1000),sizes=['M','L'],category='Custom',color='Blue',image=shirt['image'])])
  for overrides in [dict(front=1450,back=1550,both=2100),dict(both=1950)]:
   p['rules']['shirt']['print_prices']=overrides
   self.ok('product-save',**p)
   self.assertEqual(catalog()[0]['print_prices'],dict({'front':1000,'back':1000,'both':1000},**overrides))
   p=next(v for v in self.f.call('pos/catalog-config')[1]['products'] if v['id']==p['id'])
   self.assertEqual(p['rules']['shirt']['print_prices'],overrides)
   self.assertEqual(p['price'],1000)
  for invalid in [dict(front=-1),dict(both=0),dict(back=2.5),dict(side=300)]:
   self.assertEqual(self.post('product-save',name='X',category='Retail',price=1000,taxable=True,rules=dict(rules,shirt=dict(shirt,print_prices=invalid)))[0],400)
  p['rules']['shirt']['listed']=False
  self.ok('product-save',**p)
  self.assertEqual(catalog(),[])
  for invalid in [dict(rules,store_id='thrift-mart'),dict(rules,open_priced=True),dict(rules,shirt=dict(shirt,image='data:image/jpeg;base64,AAAA')),dict(rules,shirt=dict(shirt,image='https://example.com/t.jpg'))]:
   self.assertEqual(self.post('product-save',name='X',category='Retail',price=1000,taxable=True,rules=invalid)[0],400)
