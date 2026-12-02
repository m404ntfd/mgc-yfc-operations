"""Receipt totals are mandatory, exact cents, and never inferred for old uploads."""
import base64
import unittest
from test_update_coordination import CoordinatorFixture
import server


class ReceiptTotalTests(unittest.TestCase):
 def setUp(self):
  self.f=CoordinatorFixture();self.addCleanup(self.f.close)
  self.data=dict(id='a'*32,category='Multiple Categories',filename='receipt.pdf',body=base64.b64encode(b'%PDF-1.4 original').decode())

 def test_required_amount_is_validated_for_staff_and_guest(self):
  guest=self.f.client('g')
  assignee=self.f.call('receipt-users',client=guest)[1]['users'][0]['id']
  for client in [self.f.admin,guest]:
   data=dict(self.data,assignee=assignee)
   self.assertEqual(self.f.call('receipt-submit',data,client)[0],400)
   for amount in [None,True,False,'1234',12.34,-1,1000000000,float('nan'),float('inf')]:
    with self.subTest(amount=amount):
     self.assertEqual(self.f.call('receipt-submit',dict(data,total_cents=amount),client)[0],400)
  with server.connect() as c:
   for table in ['receipts','receipt_details','receipt_ownership','receipt_amounts']:
    self.assertEqual(c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],0)

 def test_exact_totals_builtin_choice_and_idempotent_retry(self):
  call=self.f.call
  self.assertEqual(call('receipt-categories')[1]['categories'],['Multiple Categories'])
  call('admin/receipt-categories',dict(categories=['Supplies','Multiple Categories','Ministry']))
  categories=call('receipt-categories')[1]
  self.assertEqual(categories['categories'],['Multiple Categories','Ministry','Supplies'])
  self.assertEqual(categories['configured_categories'],['Ministry','Supplies'])
  for i,total in enumerate([123456,0,999999999]):
   data=dict(self.data,id=f'{i+1:032x}',total_cents=total)
   self.assertEqual(call('receipt-submit',data)[0],200)
   self.assertEqual(call('receipt-submit',data)[0],200)
   # A repeated request must not duplicate the receipt or replace its amount.
   self.assertEqual(call('receipt-submit',dict(data,total_cents=75))[0],409)
  rows=call('receipts?scope=all&sort=amount&direction=asc')[1]['receipts']
  self.assertEqual([row['total_cents'] for row in rows],[0,123456,999999999])
  self.assertEqual(call('receipts?scope=all&category=Multiple%20Categories')[1]['total'],3)
  self.assertEqual(len(call('admin/receipts')[1]['receipts']),3)
  call('admin/receipt-categories',dict(categories=[]))
  self.assertEqual(call('receipt-categories')[1]['categories'],['Multiple Categories'])

 def test_legacy_migration_preserves_records_and_unknown_total(self):
  # This database exists only in the test's temporary directory.
  with server.connect() as c:
   c.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)",('b'*32,100,'Admin','Legacy','old.pdf','application/pdf',b'%PDF-1.4 old','fixture'))
   c.execute('INSERT INTO receipt_details VALUES(?,?,?)',('b'*32,1,0))
   c.execute('DROP TABLE receipt_amounts')
   before={name:[tuple(row) for row in c.execute('SELECT * FROM '+name)] for name in ['receipts','receipt_details','work_periods','work_breaks','jobs','photos']}
  server.init();server.init()
  with server.connect() as c:
   for name,rows in before.items():self.assertEqual([tuple(row) for row in c.execute('SELECT * FROM '+name)],rows,name)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM receipt_amounts').fetchone()[0],0)
  self.assertIsNone(self.f.call('receipts?scope=all')[1]['receipts'][0]['total_cents'])


if __name__=='__main__':unittest.main()
