"""Receipt category allocations preserve originals, permissions and revision history."""
import base64
import sqlite3
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
import server
from test_update_coordination import CoordinatorFixture


class ReceiptAllocationTests(unittest.TestCase):
 def setUp(self):
  self.f=CoordinatorFixture();self.addCleanup(self.f.close)
  self.ident='a'*32;self.path='receipt-allocation/'+self.ident
  self.f.call('admin/receipt-categories',dict(categories=['Office','Ministry']))
  data=dict(id=self.ident,category='Multiple Categories',filename='receipt.pdf',body=base64.b64encode(b'%PDF-1.4 original').decode(),total_cents=1324)
  self.assertEqual(self.f.call('receipt-submit',data)[0],200)
  self.lines=[dict(description='Paper',category='Office',amount_cents=1000,taxable=True),dict(description='Copies',category='Office',amount_cents=50,taxable=True),dict(description='Donation',category='Ministry',amount_cents=200,taxable=False)]
  self.payload=dict(revision=0,tax_millis=7000,lines=self.lines)

 def test_rounding_revisions_audit_and_original_preservation(self):
  with server.connect() as c:
   originals={t:[tuple(r) for r in c.execute('SELECT * FROM '+t)] for t in ['receipts','receipt_amounts','receipt_details','receipt_ownership','work_periods','work_breaks','jobs','photos']}
  self.assertEqual(self.f.call(self.path)[1]['tax_millis'],7000)
  code,result=self.f.call(self.path,self.payload);self.assertEqual(code,200,result)
  self.assertEqual([r['tax_cents'] for r in result['lines']],[70,4,0]);self.assertEqual(result['remaining_cents'],0)
  self.assertEqual(self.f.call(self.path,self.payload)[1]['revision'],1)  # Lost-response retry.
  changed=dict(self.payload,lines=self.lines[:1])
  self.assertEqual(self.f.call(self.path,changed)[0],409)
  code,partial=self.f.call(self.path,dict(changed,revision=1));self.assertEqual(code,200,partial);self.assertEqual(partial['remaining_cents'],254)
  server.init();server.init()
  with server.connect() as c:
   for t,rows in originals.items():self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM '+t)],rows,t)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_allocation_history').fetchone()[0],2)
   self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action LIKE 'receipt-allocation %'").fetchone()[0],2)
   self.assertIn('Copies',c.execute('SELECT body FROM receipt_allocation_history WHERE revision=1').fetchone()[0])
  folder=Path(self.f.tmp.name)/'allocation-backup'
  self.assertEqual(self.f.call('admin/backup-settings',dict(folder=str(folder),enabled=False))[0],200)
  self.assertEqual(self.f.call('admin/backup-now',{})[0],200)
  with zipfile.ZipFile(next(folder.glob('*.zip'))) as archive:
   restored=Path(self.f.tmp.name)/'restored.db';restored.write_bytes(archive.read('schedule.db'))
  with closing(sqlite3.connect(restored)) as c:
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_allocation_history').fetchone()[0],2)
   self.assertEqual(c.execute('SELECT revision FROM receipt_allocations').fetchone()[0],2)
   self.assertEqual(c.execute('SELECT body FROM receipts').fetchone()[0],b'%PDF-1.4 original')

 def test_access_is_checked_on_every_read_and_save(self):
  from test_ui_helpers import clock_in_test_user
  clock_in_test_user(self.f.call,'Employee')
  person=self.f.client('b');self.f.call('login',dict(name='Employee',password='testpassword'),person)
  for data in [None,self.payload]:self.assertEqual(self.f.call(self.path,data,person)[0],403)
  guest=self.f.client('g')
  for data in [None,self.payload]:self.assertEqual(self.f.call(self.path,data,guest)[0],401)
  self.f.call('admin/permissions',dict(name='Employee',grants={'view_all_receipts':True}))
  self.assertEqual(self.f.call(self.path,self.payload,person)[0],200)
  self.assertEqual(self.f.call(self.path,client=person)[1]['updated_by'],'Employee')
  self.f.call('admin/permissions',dict(name='Employee',grants={'view_all_receipts':False}))
  for data in [None,dict(self.payload,revision=1)]:self.assertEqual(self.f.call(self.path,data,person)[0],403)

 def test_invalid_or_overallocated_lines_never_save(self):
  cases=[dict(self.payload,tax_millis=x) for x in [True,-1,100001,7.1,'7000',None]]
  cases += [dict(self.payload,revision=x) for x in [True,-1,'0',None]]
  cases += [dict(self.payload,lines=x) for x in [None,{},['bad'],self.lines*34]]
  for field,values in [('amount_cents',[True,-1,12.5,'100',1000000000,None]),('category',['Multiple Categories','Unknown','',None]),('taxable',[1,'true',None]),('description',['x'*201,None])]:
   cases += [dict(self.payload,lines=[dict(self.lines[0],**{field:v})]) for v in values]
  cases.append(dict(self.payload,lines=[dict(self.lines[0],amount_cents=1324)]))
  for data in cases:
   with self.subTest(data=data):self.assertIn(self.f.call(self.path,data)[0],[400,409])
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_allocations').fetchone()[0],0)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_allocation_history').fetchone()[0],0)
  forged=dict(self.payload,lines=[dict(self.lines[0],amount_cents=1,tax_cents=999,total_cents=999)])
  self.assertEqual(self.f.call(self.path,forged)[1]['lines'][0]['total_cents'],1)

 def test_rate_precision_removed_categories_and_legacy_receipts(self):
  result=self.f.call(self.path,dict(self.payload,tax_millis=7125,lines=[self.lines[0]]))[1]
  self.assertEqual(result['lines'][0]['tax_cents'],71)
  self.f.call('admin/receipt-categories',dict(categories=['Ministry']))
  result=self.f.call(self.path,dict(self.payload,revision=1,lines=[dict(self.lines[0],taxable=False)]))[1]
  self.assertEqual(result['lines'][0]['category'],'Office');self.assertEqual(result['lines'][0]['tax_cents'],0)
  with server.connect() as c:
   c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',('b'*32,100,'Admin','Multiple Categories','old.pdf','application/pdf',b'%PDF-old','fixture'))
  self.assertIsNone(self.f.call('receipt-allocation/'+'b'*32)[1]['receipt']['total_cents'])
  self.assertEqual(self.f.call('receipt-allocation/'+'b'*32,self.payload)[0],400)
  self.assertEqual(self.f.call('receipt-allocation/'+'c'*32)[0],404)

 def test_manage_single_category_and_explicit_legacy_total_preserves_originals(self):
  ident='b'*32;path='receipt-allocation/'+ident
  with server.connect() as c:
   c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',(ident,100,'Admin','Office','old.pdf','application/pdf',b'%PDF-old-original','fixture'))
   original=tuple(c.execute('SELECT * FROM receipts WHERE id=?',(ident,)).fetchone())
  self.assertIsNone(self.f.call(path)[1]['receipt']['total_cents'])
  # Invalid, unauthorized, stale and overallocated submissions cannot partially record a total.
  invalid=[dict(self.payload,receipt_total_cents=x) for x in [None,True,-1,'1324',13.24,1000000000]]
  invalid += [dict(self.payload,receipt_total_cents=1323),dict(self.payload,receipt_total_cents=1324,revision=3),dict(self.payload,receipt_total_cents=1324,lines=[dict(self.lines[0],category='Unknown')])]
  for payload in invalid:
   with self.subTest(payload=payload):self.assertIn(self.f.call(path,payload)[0],[400,409])
  payload=dict(self.payload,receipt_total_cents=1324)
  person=self.f.client('b');self.f.call('login',dict(name='Employee',password='testpassword'),person)
  self.assertEqual(self.f.call(path,payload,person)[0],403)
  with server.connect() as c:
   self.assertIsNone(c.execute('SELECT * FROM receipt_amounts WHERE receipt_id=?',(ident,)).fetchone())
   self.assertEqual(c.execute('SELECT COUNT(*) FROM audit WHERE job=? AND action LIKE ?', (ident,'receipt-total %')).fetchone()[0],0)
  code,result=self.f.call(path,payload);self.assertEqual(code,200,result)
  self.assertEqual(result['receipt']['category'],'Office');self.assertEqual(result['receipt']['total_cents'],1324)
  self.assertEqual(result['remaining_cents'],0)
  self.assertEqual(self.f.call(path,payload)[1]['revision'],1)  # Retry after a lost save response.
  self.assertEqual(self.f.call(path,dict(payload,revision=1,receipt_total_cents=1500))[0],409)
  code,result=self.f.call(path,dict(self.payload,revision=1,lines=self.lines[:1]));self.assertEqual(code,200,result)
  self.assertEqual(result['receipt']['total_cents'],1324);self.assertEqual(result['remaining_cents'],254)
  server.init()
  with server.connect() as c:
   self.assertEqual(tuple(c.execute('SELECT * FROM receipts WHERE id=?',(ident,)).fetchone()),original)
   self.assertEqual(c.execute('SELECT total_cents FROM receipt_amounts WHERE receipt_id=?',(ident,)).fetchone()[0],1324)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_allocation_history WHERE receipt_id=?',(ident,)).fetchone()[0],2)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM audit WHERE job=? AND action LIKE ?', (ident,'receipt-total %')).fetchone()[0],1)


if __name__=='__main__':unittest.main()
