"""Receipt access remains server-enforced; viewing/exporting cannot change records."""
import base64
from test_ui_helpers import clock_in_test_user
from contextlib import closing
import http.cookiejar
import sqlite3
import unittest
import urllib.error
import urllib.request
from pathlib import Path
# Import the module so unittest does not collect and rerun its TestCase here.
# The complete server tests already run in their own release-check step.
import test_server as fixture

class OfficeReceiptTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):fixture.Tests.setUpClass()
 @classmethod
 def tearDownClass(cls):fixture.Tests.tearDownClass()
 def test_shared_access_files_and_unchanged_records(self):
  call=fixture.Tests.call;call('setup',dict(name='Admin',password='testpassword'))
  clients={}
  for name in ('Submitter','Accounting','Other'):
   call('user',dict(name=name,password='testpassword'))
   clients[name]=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
   call('login',dict(name=name,password='testpassword'),clients[name])
   clock_in_test_user(call,name)
  call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':True,'submit_receipts':False}))
  call('admin/receipt-categories',dict(categories=['Ministry']))
  body=b'%PDF-1.4\noriginal receipt'
  ident='a'*32
  self.assertEqual(call('receipt-submit',dict(id=ident,category='Ministry',filename='Original receipt.pdf',body=base64.b64encode(body).decode(),total_cents=2475,reimbursement_required=True),clients['Submitter'])[0],200)
  def records():
   with closing(sqlite3.connect(Path(fixture.Tests.tmp.name)/'schedule.db')) as c:
    return {t:c.execute('SELECT * FROM '+t).fetchall() for t in ('receipts','receipt_ownership','receipt_details','receipt_categories','work_periods','work_breaks','jobs','photos')}
  def get(path,client):
   try:
    with client.open(f'http://127.0.0.1:{fixture.Tests.port}'+path) as r:return r.status,r.headers,r.read()
   except urllib.error.HTTPError as e:return e.code,e.headers,e.read()
  before=records()
  for name in ('Submitter','Accounting'):
   status,headers,data=get('/api/receipt-file/'+ident,clients[name]);self.assertEqual(status,200);self.assertEqual(data,body)
   self.assertEqual(headers['Cache-Control'],'no-store');self.assertEqual(headers['X-Frame-Options'],'DENY');self.assertIn("frame-ancestors 'none'",headers['Content-Security-Policy'])
  self.assertEqual(get('/api/receipt-file/'+ident,clients['Other'])[0],404)
  self.assertEqual(get('/api/receipt-file/'+ident,urllib.request.build_opener())[0],401)
  self.assertEqual(call('receipts?scope=all',client=clients['Submitter'])[0],403)
  data=call('receipts?scope=all',client=clients['Accounting'])[1];self.assertEqual(data['total'],1);self.assertEqual(data['receipts'][0]['id'],ident)
  self.assertEqual(call('receipts?scope=mine',client=clients['Other'])[1]['total'],0)
  self.assertEqual(call('admin/receipt-categories',dict(categories=['Changed']),clients['Accounting'])[0],403)
  self.assertEqual(records(),before)

  status,headers,_=get('/office-receipts',clients['Accounting']);self.assertEqual(status,200);self.assertEqual(headers['X-Frame-Options'],'SAMEORIGIN')
  self.assertEqual(get('/',clients['Accounting'])[1]['X-Frame-Options'],'DENY')
  call('admin/permissions',dict(name='Accounting',grants={'view_all_receipts':False}))
  self.assertEqual(get('/api/receipt-file/'+ident,clients['Accounting'])[0],404)
  self.assertEqual(call('receipts?scope=all',client=clients['Accounting'])[0],403)
  self.assertEqual(records(),before)

 def test_pdf_library_routes_are_local_and_allowlisted(self):
  def get(path):
   try:
    with urllib.request.urlopen(f'http://127.0.0.1:{fixture.Tests.port}'+path) as r:return r.status,r.headers,r.read()
   except urllib.error.HTTPError as e:return e.code,e.headers,e.read()
  status,headers,body=get('/receipt-pdf/pdf.mjs');self.assertEqual(status,200);self.assertIn('javascript',headers['Content-Type']);self.assertIn(b'pdfjs',body)
  self.assertEqual(get('/receipt-pdf/../server.py')[0],404)
  self.assertEqual(get('/receipt-pdf/not-in-library.mjs')[0],404)

if __name__=='__main__':unittest.main()
