import base64,io,json,unittest,urllib.request,urllib.error,zipfile,uuid
from test_update_coordination import CoordinatorFixture

class Studio(unittest.TestCase):
 def setUp(self):
    from unittest.mock import patch
    limits=patch("server.print_pickup_rates",{});limits.start();self.addCleanup(limits.stop)
    self.f=CoordinatorFixture();self.addCleanup(self.f.close)
    self.url='http://127.0.0.1:'+str(self.f.port)
    self.rev=0
    self.rows=self.act('read')['records']

 def act(self,op,status=200,**kw):
    code,result=self.f.call('print-shop/studio',dict(op=op,revision=self.rev,**kw))
    self.assertEqual(code,status,str(result)[:190])
    self.rev=result.get('revision',self.rev)
    return result

 def public(self,path='store',payload=None,status=200):
    req=urllib.request.Request(self.url+'/api/print-shop/'+path,data=json.dumps(payload).encode() if payload else None,headers={'Origin':self.url,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req) as res:
            self.assertEqual(status,res.status)
            return json.load(res) if 'json' in res.headers['Content-Type'] else res.read()
    except urllib.error.HTTPError as err:
        with err:self.assertEqual(err.code,status,err.read()[:200])

 def test_zip_parts(self):
    import server
    self.assertEqual(server.STUDIO_LIMIT,256*1024*1024)
    z=base64.b64decode(self.act('export')['zip'])
    def chunk(offset,part,status=200,**kw):
        return self.act('chunk',status,offset=offset,data=base64.b64encode(part).decode(),**kw)
    chunk(0,z,400,size=server.STUDIO_LIMIT+1)
    first=chunk(0,z[:100],size=len(z))
    key=first['upload']
    self.addCleanup(server.studio_drop,'Admin',key)
    self.act('preview',400,upload=key)
    chunk(99,z[100:],400,size=len(z),upload=key)
    chunk(100,z[100:]+b'x',400,size=len(z),upload=key)
    chunk(100,z[100:],size=len(z),upload=key)
    preview=self.act('preview',upload=key)
    self.act('import',400,upload=key,token=preview['token'])
    self.act('import',400,upload=key,token='invalid',replace=True)
    self.act('import',upload=key,token=preview['token'],replace=True)
    self.act('preview',400,upload=key)

 def test_catalog(self):
    import server
    from PIL import Image
    self.assertEqual(len([x for x in self.rows if x['kind']=='category']),9)
    self.assertFalse(self.public()['records'])
    self.public('draft',status=401)
    employee=self.f.client('x')
    self.f.call('login',dict(name='Employee',password='testpassword'),employee)
    self.assertEqual(self.f.call('print-shop/studio',dict(op='export'),employee)[0],403)
    item=next(x for x in self.rows if x['id']=='starter')
    item.update(visible=True,groups=[],categories=[],components=[dict(label='Cotton',qty=48,substitution='Performance',extra=100)],image='images/tee.png',artwork='artwork/test.pdf',tiers=[dict(qty=2,price=76000)])
    buf=io.BytesIO();Image.new('RGB',(12,12),'red').save(buf,'PNG')
    files=[dict(path=k,data=base64.b64encode(v).decode()) for k,v in [(item['image'],buf.getvalue()),(item['artwork'],b'%PDF-private')]]
    self.act('save',records=self.rows,files=files)
    self.public('images/tee.png',status=404)
    self.act('publish',400,confirm=True)
    self.act('verify',id='starter')
    self.act('publish',confirm=True)
    self.assertNotIn('artwork',str(self.public()))
    self.assertEqual(self.act('artwork',id='starter')['data'],files[1]['data'])
    self.assertEqual(self.public('images/tee.png'),buf.getvalue())
    self.public('images/test.pdf',status=404)
    self.public('draft-images/tee.png',status=401)
    item['price']=80000
    self.act('save',records=self.rows)
    self.act('publish',400,confirm=True)
    self.assertEqual(self.public()['records'][0]['price'],76800)
    self.assertEqual(self.f.call('print-shop/studio',dict(op='save',records=[],revision=0))[0],409)
    data=dict(key=str(uuid.uuid4()),name='Sample',phone='2285550123',email='test@example.org',intent='Pickup',version=self.public()['version'],storefront=True,cart=[dict(id='starter',choices={},qty=2,cents=1,substitutions=[0],art=[])])
    self.public('pickup',data,400)
    data['cart'][0]['cents']=152200
    self.assertEqual(self.public('pickup',data),self.public('pickup',data))
    self.assertEqual(self.f.call('print-orders')[1]['orders'][0]['items'][0]['cents'],152200)
    for intent in ['Quote','Price match']:
        self.public('pickup',dict(data,intent=intent,key=str(uuid.uuid4()),notes='Call first',cart=[dict(qty=1,art=[])]))
    reqs=self.act('requests')['requests']
    self.assertEqual(len(reqs),3)
    self.assertEqual(reqs[0]['intent'],'Price match')

    self.assertEqual(self.f.call('print-shop/studio',dict(op='review',revision=0,status='Quoted',id=reqs[0]['id'],note='Test'))[0],200)
    z=self.act('export')['zip']
    self.assertEqual(zipfile.ZipFile(io.BytesIO(base64.b64decode(z))).read('artwork/test.pdf'),b'%PDF-private')
    preview=self.act('preview',zip=z)
    self.assertEqual(len(preview['matching']),len(self.rows))
    self.act('import',400,zip=z,token=preview['token'])
    self.assertFalse(any(x['visible'] for x in self.act('import',zip=z,token=preview['token'],replace=True)['records']))
    self.assertTrue(self.public()['records'])
    self.act('save',400,records=self.rows+[self.rows[0]])
    self.act('preview',400,zip='bad')
    with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM studio_requests').fetchone()[0],3)

 def test_quantity_and_minimum(self):
    x=next(x for x in self.rows if x['id']=='bring-your-own')
    x.update(visible=True,categories=[],groups=['size'],tiers=[dict(qty=4,price=800)])
    next(y for y in self.rows if y['id']=='size')['visible']=True
    self.act('save',records=self.rows)
    self.act('publish',400,confirm=True)
    self.act('verify',id=x['id'])
    self.act('publish',confirm=True)
    def send(lines,status=200):
        data=dict(key=str(uuid.uuid4()),name='Test only',phone='2285550123',intent='Pickup',version=self.public()['version'],storefront=True,
             cart=[dict(id=x['id'],choices=dict(size=size),qty=qty,art=[],cents=cents,substitutions=[]) for size,qty,cents in lines])
        self.public('pickup',data,status)
    send([('S',1,1000)],400)
    send([('S',1,2000)])
    send([('S',1,1000),('M',1,1000)])
    send([('S',2,1600),('L',2,1600)])
    send([('No such size',2,1600)],400)
    self.assertEqual(len(self.act('requests')['requests']),3)

 def test_untrusted_archives(self):
    def preview(data,name=''):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('catalog.json',json.dumps(dict(schema_version=1,records=data)))
            if name:z.writestr(name,b'not an image')
        self.act('preview',400,zip=base64.b64encode(buf.getvalue()).decode())
    a=self.rows[0]
    preview([a,a])
    preview([a,dict(a,id='other')])
    preview([dict(a,image='images/../artwork/a.png')],'images/../artwork/a.png')
    preview([dict(a,image='images/a.png')],'images/a.png')
    preview([dict(a,artwork='images/logo.png')])
    self.assertEqual(self.act('read')['revision'],0)

 def test_original_picker(self):
    from PIL import Image
    x=next(x for x in self.rows if x['id']=='custom-1')
    for r in self.rows:r['visible']=r['id'] in [x['id'],*x['groups'],*x['categories']]
    self.act('save',records=self.rows)
    self.act('publish',400,confirm=True)
    self.act('verify',id=x['id'])
    self.act('publish',confirm=True)
    item=dict(id=x['id'],choices={'color':'Navy','tee-placement':'Front and back'},size_key='tee-size',
              sizes=[dict(size='M',qty=1,cents=2100),dict(size='Youth L',qty=1,cents=1850)],art=[],substitutions=[])
    data=dict(key=str(uuid.uuid4()),name='Sample',phone='2285550123',intent='Pickup',version=self.public()['version'],storefront=True,cart=[item])
    self.public('pickup',data,400)
    buf=io.BytesIO();Image.new('RGB',(12,12),'blue').save(buf,'PNG')
    item['art']=[base64.b64encode(buf.getvalue()).decode()]
    self.public('pickup',data)
    order=self.f.call('print-orders')[1]['orders'][0]
    self.assertEqual(sum(i['cents'] for i in order['items']),3950)
    self.assertIn('Navy',order['items'][1]['name'])
    next(r for r in self.rows if r['id']=='tee-size')['options'][0]['extra']=175
    self.act('save',records=self.rows)
    self.act('publish',400,confirm=True)
