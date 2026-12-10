"""Product tag choices are quoted and saved atomically without rewriting history."""
import datetime as dt
import json
import unittest
import uuid
from unittest.mock import patch
import server
import test_retail_workflows as workflow


class ProductColorTagTests(unittest.TestCase):
    setUp=workflow.WorkflowTests.setUp
    tearDown=workflow.WorkflowTests.tearDown
    post=workflow.WorkflowTests.post
    ok=workflow.WorkflowTests.ok
    product=workflow.WorkflowTests.product
    cart=workflow.WorkflowTests.cart
    add=workflow.WorkflowTests.add

    def rules(self,**changes):
        settings=self.f.call('pos/thrift-config')[1]['settings']
        settings.update(changes)
        return self.ok('thrift-settings',**settings)['settings']

    def tag(self,name='Blue',**changes):
        value=dict(name=name,color='#2255aa',bps=5000,days=list(range(7)),categories=[],**{'from':'','to':''})
        value.update(changes)
        return value

    def offer(self,product):
        status,result=self.f.call('pos/thrift-product-tags?product='+product['id'])
        self.assertEqual(status,200,result)
        return result

    def selection(self,product,name='Blue'):
        offer=self.offer(product)
        return dict(color_tag=name,color_tag_revision=offer['revision'])

    def saved_cart(self,cart):
        with server.connect() as c:return tuple(c.execute('SELECT * FROM pos_carts WHERE id=?',(cart['id'],)).fetchone())

    def test_product_setting_validation_permissions_and_old_editor_preservation(self):
        self.rules(tags=[self.tag()])
        p=self.product()
        self.assertFalse(p['rules']['use_color_tags'])
        self.assertFalse(self.offer(p)['enabled'])
        p['rules']['use_color_tags']=True
        self.ok('product-save',**p)
        p=self.offer(p)['product']
        p['rules'].pop('use_color_tags')  # Older OFFICE clients must not silently turn it off.
        self.ok('product-save',**p)
        p=self.offer(p)['product']
        self.assertTrue(p['rules']['use_color_tags'])
        p['rules']['use_color_tags']='true'
        self.assertEqual(self.post('product-save',**p)[0],400)
        self.f.call('admin/permissions',dict(name='Employee',grants={'use_pos':True},can_create=False,see_requests=False))
        employee=self.f.client('color-tags-employee')
        self.f.call('login',dict(name='Employee',password='testpassword'),employee)
        self.assertEqual(self.post('product-save',client=employee,**p)[0],403)

    def test_open_price_add_snapshot_retry_quantity_tax_sale_and_refund(self):
        self.rules(tags=[self.tag()])
        p=self.product(rules={'use_color_tags':True,'open_priced':True})
        cart=self.cart()
        args=dict(cart=cart['id'],revision=cart['revision'],product=p['id'],quantity=1,open_price=999,
                  request=uuid.uuid4().hex,**self.selection(p))
        first=self.f.call('pos/add',args)
        self.assertEqual(first[0],200,first)
        self.assertEqual(self.f.call('pos/add',args),first)
        cart=first[1]['cart'];line=cart['lines'][0]
        self.assertEqual((line['entered_price'],line['tag']['discount'],cart['subtotal'],cart['tax'],cart['total']),(999,500,499,50,549))
        self.rules(tags=[self.tag(bps=2500)])
        cart=self.ok('quantity',cart=cart['id'],revision=cart['revision'],index=0,quantity=3)['cart']
        self.assertEqual((cart['subtotal'],cart['tax'],cart['lines'][0]['tag']['bps']),(1498,150,5000))
        cart=self.ok('hold',cart=cart['id'],revision=cart['revision'])['cart']
        cart=self.ok('resume',cart=cart['id'],revision=cart['revision'])['cart']
        sale=self.ok('cash',cart=cart['id'],revision=cart['revision'],tender=2000)['sale']
        self.rules(tags=[])
        refund=self.ok('refund',sale=sale['id'],lines=[{'index':0,'quantity':3}],reason='Test tag return',refund_revision=0,
                       policy_revision=self.f.call('pos/policies')[1]['policy']['revision'],confirmed=True)['refund']
        self.assertEqual(refund['total'],1648)
        self.assertEqual(self.f.call('pos/sales')[1]['sales'][0],sale)
        today=dt.date.today().isoformat()
        self.assertEqual(self.f.call('pos/thrift-reports?from='+today+'&to='+today)[1]['colors']['Blue'],[0,0,0])

    def test_bad_missing_disabled_and_stale_selection_leave_cart_unchanged(self):
        self.rules(tags=[self.tag()])
        plain=self.product(name='Plain')
        p=self.product(name='Tagged',rules={'use_color_tags':True,'open_priced':True})
        cart=self.add(self.cart(),plain);before=self.saved_cart(cart)
        base=dict(cart=cart['id'],revision=cart['revision'],product=p['id'],quantity=1,open_price=1000)
        selected=self.selection(p)
        for values in ({},dict(color_tag=True,color_tag_revision=selected['color_tag_revision']),dict(selected,color_tag='Missing'),dict(selected,color_tag_revision='stale')):
            self.assertIn(self.post('add',**base,**values)[0],(400,409))
            self.assertEqual(self.saved_cart(cart),before)
        self.assertEqual(self.post('add',**dict(base,product=plain['id'],open_price=None),**selected)[0],409)
        self.rules(tags=[self.tag(bps=2500)])
        self.assertEqual(self.post('add',**base,**selected)[0],409)
        self.assertEqual(self.saved_cart(cart),before)
        cart=self.ok('add',**base,**self.selection(p,''))['cart']
        self.assertEqual(cart['lines'][-1]['subtotal'],1000)
        self.assertNotIn('tag',cart['lines'][-1])
        p=self.offer(p)['product'];p['rules']['use_color_tags']=False;self.ok('product-save',**p)
        self.assertEqual(self.post('add',**dict(base,revision=cart['revision']),**selected)[0],409)

    def test_server_calendar_category_and_promotion_rates(self):
        today=dt.date.today()
        self.rules(tags=[self.tag(),self.tag('Future',**{'from':(today+dt.timedelta(days=1)).isoformat()}),
                         self.tag('Expired',**{'to':(today-dt.timedelta(days=1)).isoformat()}),
                         self.tag('Other day',days=[(today.weekday()+1)%7]),self.tag('Other category',categories=['Other'])])
        p=self.product(rules={'use_color_tags':True})
        self.assertEqual([t['bps'] for t in self.offer(p)['tags']],[5000,0,0,0,0])
        cart=self.add(self.cart(),p,**self.selection(p,'Other category'))
        self.assertEqual(cart['lines'][0]['tag']['discount'],0)
        now=dt.datetime.now(dt.timezone.utc)
        promo=self.product(name='Promo',rules={'use_color_tags':True,'promo_price':800,'promo_from':(now-dt.timedelta(hours=1)).isoformat(),'promo_until':(now+dt.timedelta(hours=1)).isoformat()})
        self.assertEqual(self.offer(promo)['tags'][0]['bps'],0)
        cart=self.add(cart,promo,**self.selection(promo))
        self.assertEqual((cart['lines'][-1]['subtotal'],cart['lines'][-1]['tag']['discount']),(800,0))
        # A schedule boundary between selection and save requires reviewing the new rate.
        selected=self.selection(p)
        class Tomorrow(dt.date):
            @classmethod
            def today(cls):return today+dt.timedelta(days=1)
        with patch.object(server.dt,'date',Tomorrow):
            self.assertEqual(self.post('add',cart=cart['id'],revision=cart['revision'],product=p['id'],quantity=1,**selected)[0],409)

    def test_modifiers_weight_and_existing_intake_keep_correct_prices(self):
        self.rules(tags=[self.tag()])
        p=self.product(rules={'use_color_tags':True,'open_priced':True,'modifiers':[{'id':'size','name':'Size','required':True,'options':[{'id':'large','name':'Large','price':200}]}]})
        cart=self.add(self.cart(),p,open_price=1000,choices={'size':'large'},**self.selection(p))
        self.assertEqual((cart['subtotal'],cart['tax']),(600,60))
        weighted=self.product(name='Weight',price=200,rules={'use_color_tags':True,'sold_by_weight':True})
        cart=self.add(cart,weighted,weight='2.5',**self.selection(weighted))
        self.assertEqual((cart['lines'][-1]['subtotal'],cart['lines'][-1]['tax']),(250,25))
        item=self.ok('thrift-intake-create',name='Unique',category='Retail',price=4000,taxable=False,tag='Blue')['item']
        cart=self.ok('add',cart=cart['id'],revision=cart['revision'],product=item['product'],quantity=1)['cart']
        self.assertEqual((cart['lines'][-1]['subtotal'],cart['lines'][-1]['tag']['discount']),(2000,2000))
        p=self.offer(dict(id=item['product']))['product'];p['rules']['use_color_tags']=True
        self.assertEqual(self.post('product-save',**p)[0],400)
        self.assertEqual(self.post('product-save',name='Bundle',category='Retail',price=1000,taxable=True,rules={'components':[{'product':weighted['id'],'quantity':1}],'use_color_tags':True})[0],400)

    def test_product_changes_do_not_rewrite_operational_records(self):
        self.rules(tags=[self.tag()]);p=self.product();cart=self.add(self.cart(),p)
        self.ok('cash',cart=cart['id'],revision=cart['revision'],tender=2000)
        with server.connect() as c:
            owner=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
            c.execute("INSERT INTO work_periods VALUES(901,?,1200,NULL,'Office',NULL)",(owner,))
            c.execute('INSERT INTO work_breaks VALUES(902,901,1300,NULL)')
            c.execute('INSERT INTO jobs VALUES(?,?,?)',('Delivery',903,json.dumps({'type':'Delivery','customer':'Protected','notes':'Keep'})))
            c.execute('INSERT INTO photos VALUES(?,?,?)',('Delivery',0,b'protected'))
            tables=('users','work_periods','work_breaks','jobs','photos','pos_sales','pos_carts','retail_refunds')
            before={t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in tables}
        p['rules']['use_color_tags']=True;self.ok('product-save',**p)
        with server.connect() as c:
            server.thrift_init(c)
            for table,rows in before.items():self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM '+table)],rows,table)


if __name__=='__main__':unittest.main()
