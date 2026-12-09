"""Receipt table queries are paged, allowlisted, permission checked and read only."""
import base64, http.cookiejar, sqlite3, unittest, urllib.request
from contextlib import closing
from pathlib import Path
import test_server as fixture
from test_ui_helpers import clock_in_test_user


class ReceiptTableTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls): fixture.Tests.setUpClass()
 @classmethod
 def tearDownClass(cls): fixture.Tests.tearDownClass()
 def test_filters_sort_pages_and_permissions_preserve_records(self):
  call=fixture.Tests.call
  self.assertEqual(call('setup',dict(name='Admin',password='testpassword'))[0],200)
  call('admin/receipt-categories',dict(categories=['Office','Thrift Mart']))
  clients={}
  for name in ['Employee','Accounting']:
   call('user',dict(name=name,password='testpassword'))
   clients[name]=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
   call('login',dict(name=name,password='testpassword'),clients[name])
   clock_in_test_user(call,name)
  call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':True}))
  for i,name in enumerate(['Zulu.pdf','bravo.pdf','Alpha.pdf','delta.pdf','Echo.pdf','foxtrot.pdf']):
   data=dict(id=f'{i+1:032x}',category='Office' if i%2 else 'Thrift Mart',filename=name,body=base64.b64encode(b'%PDF-1.4 receipt').decode(),total_cents=2475,reimbursement_required=i%2==0)
   self.assertEqual(call('receipt-submit',data,clients['Employee'] if i%2 else None)[0],200)
  def records():
   with closing(sqlite3.connect(Path(fixture.Tests.tmp.name)/'schedule.db')) as c:
    return {t:c.execute('SELECT * FROM '+t+' ORDER BY rowid').fetchall() for t in ['receipts','receipt_details','receipt_ownership','work_periods','work_breaks','jobs','photos']}
  before=records()
  def query(tail='',client=None):
   status,data=call('receipts?scope=all'+tail,client=client or clients['Accounting']);self.assertEqual(status,200,data);return data
  first=query('&sort=filename&direction=asc&limit=2')
  self.assertEqual(first['total'],6);self.assertEqual(first['limit'],2)
  self.assertEqual([r['filename'] for r in first['receipts']],['Alpha.pdf','bravo.pdf'])
  second=query('&sort=filename&direction=asc&limit=2&offset=2')
  self.assertEqual([r['filename'] for r in second['receipts']],['delta.pdf','Echo.pdf'])
  self.assertFalse({r['id'] for r in first['receipts']}&{r['id'] for r in second['receipts']})
  self.assertEqual(query('&sort=filename&direction=desc&limit=1')['receipts'][0]['filename'],'Zulu.pdf')
  self.assertEqual(query('&reimbursement=required')['total'],3)
  self.assertEqual(query('&category=Office&reimbursement=not-required')['total'],3)
  self.assertEqual(query('&search=employee')['total'],3)
  self.assertEqual(query('&search=ALPHA')['total'],1)
  self.assertEqual(query('&from=2000-01-01&to=2000-01-02')['total'],0)
  for tail in ['&sort=unknown','&direction=sideways','&limit=0','&limit=101','&limit=oops','&reimbursement=yes','&from=invalid','&sort=at%3BDROP%20TABLE%20receipts']:
   self.assertEqual(call('receipts?scope=all'+tail)[0],400,tail)
  self.assertEqual(call('receipts?scope=all&sort=filename&limit=2',client=clients['Employee'])[0],403)
  self.assertEqual(call('receipts?scope=mine&limit=2&sort=filename',client=clients['Employee'])[1]['total'],3)
  self.assertEqual(records(),before)
  call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':False}))
  self.assertEqual(call('receipts?scope=all&limit=1',client=clients['Accounting'])[0],403)
  self.assertEqual(records(),before)


if __name__=='__main__': unittest.main()
