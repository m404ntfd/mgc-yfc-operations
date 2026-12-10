"""Real local HTTP authorization; website/network and all data are isolated."""
import copy,json,unittest,urllib.request,urllib.error
from unittest.mock import patch
from urllib.parse import urlencode,parse_qs
import server
from test_update_coordination import CoordinatorFixture

FILTERS=dict(start='2026-12-01',end='2026-12-09',site='',page='',form='',offset=0)

def sample_report():
 return dict(service='coastyfc-website-activity',tracking_since=1796140800000,
  totals=dict(views=240,submissions=55,pages=3),
  sites=[dict(site=s,views=v,submissions=n) for s,v,n in [('coast',150,40),('thrift',70,15),('binopoly',20,0)]],
  pages=[dict(site=s,page=p,views=v,submissions=n) for s,p,v,n in [('coast','/pickup-preview',150,40),('thrift','/application',70,15),('binopoly','/',20,0)]],
  forms=[dict(site='coast',page='/pickup-preview',form='pickup',submissions=40),dict(site='thrift',page='/application',form='employment',submissions=15)],
  daily=[dict(day='2026-12-0'+str(i),views=i*6,submissions=i) for i in range(1,10)],
  submissions=[dict(site='coast',page='/pickup-preview',form='pickup',created=1796832000000-i*60000,reference='TEST-'+str(i+1)) for i in range(50)],submission_count=55,
  catalog=dict(pages=[dict(site='coast',path='/pickup-preview',label='Donation pickup request'),dict(site='thrift',path='/application',label='Employment application'),dict(site='binopoly',path='/',label='Home')],forms=['pickup','employment']))

class WebsiteActivityTests(unittest.TestCase):
 def setUp(self):
  self.f=CoordinatorFixture();server.WEBSITE_ACTIVITY_GRANTS.clear()
  self.employee=self.f.client('w');self.employee[0].addheaders.append(('X-Dispatch-Application','office'))
 def tearDown(self):self.f.close();server.WEBSITE_ACTIVITY_GRANTS.clear()
 def report(self,client=None,**change):return self.f.call('website-activity/report?'+urlencode(dict(FILTERS,**change)),client=client)
 def grant(self,enabled=True):
  self.assertEqual(self.f.call('admin/permissions',dict(name='Employee',admin=False,grants={'view_website_activity':enabled}))[0],200)
 def redeem(self,token):
  request=urllib.request.Request(f'http://127.0.0.1:{self.f.port}/api/website-activity/authorize',data=json.dumps(dict(token=token)).encode(),headers={'Content-Type':'application/json','X-Dispatch':'1'})
  try:
   with urllib.request.urlopen(request,timeout=2) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as r:return r.code,json.load(r)
 def test_authenticated_permission_only_report_without_clock_or_operational_writes(self):
  with patch.object(server,'website_activity_fetch') as fetch:
   self.assertEqual(self.report(self.f.client('n'))[0],401)
   self.grant(False);self.f.call('login',dict(name='Employee',password='testpassword'),self.employee)
   self.assertEqual(self.report(self.employee)[0],403);fetch.assert_not_called()
  self.grant();captured=[]
  def upstream(token):
   captured.append(token);status,grant=self.redeem(token);self.assertEqual(status,200,grant)
   self.assertEqual(grant['query'],FILTERS);self.assertEqual(set(grant),{'allowed','audience','query'})
   result=sample_report();result['customer']='private@example.com';result['submissions'][0]['answers']='PRIVATE';return result
  with server.connect() as c:before=list(c.iterdump())
  with patch.object(server,'website_activity_fetch',side_effect=upstream):
   status,result=self.report(self.employee);self.assertEqual(status,200,result)
   self.assertEqual(result['totals']['views'],240);self.assertNotIn('private',json.dumps(result));self.assertNotIn('PRIVATE',json.dumps(result))
  with server.connect() as c:self.assertEqual(list(c.iterdump()),before)
  self.assertEqual(self.redeem(captured[0])[0],403);self.assertFalse(server.WEBSITE_ACTIVITY_GRANTS)
 def test_one_use_expiry_and_permission_revocation(self):
  self.grant();u=dict(name='Employee',admin=False,grants={'view_website_activity':True})
  token=server.website_activity_issue(u,FILTERS);self.grant(False);self.assertEqual(self.redeem(token)[0],403)
  self.grant();token=server.website_activity_issue(u,FILTERS)
  for value in server.WEBSITE_ACTIVITY_GRANTS.values():value['expires']=0
  self.assertEqual(self.redeem(token)[0],403)
  role=self.f.call('roles',dict(name='Website reporter',grants={'view_website_activity':True}))[1]['id']
  self.f.call('admin/user-role',dict(name='Employee',role_id=role));token=server.website_activity_issue(u,FILTERS)
  self.f.call('roles',dict(id=role,name='Website reporter',grants={'view_website_activity':False}))
  self.assertEqual(self.redeem(token)[0],403)
  self.assertEqual(self.redeem('invalid')[0],403)
 def test_invalid_filters_never_fetch_and_failure_is_safe_and_retryable(self):
  for change in [dict(start='2026-02-30'),dict(end='2028-12-09'),dict(site='other'),dict(page='/customer?email=secret'),dict(form='password'),dict(offset=1)]:
   with patch.object(server,'website_activity_fetch') as fetch:
    self.assertEqual(self.report(**change)[0],400);fetch.assert_not_called()
  with patch.object(server,'website_activity_fetch',side_effect=RuntimeError('PRIVATE NETWORK CREDENTIAL')):
   status,result=self.report();self.assertEqual(status,503);self.assertNotIn('PRIVATE',json.dumps(result));self.assertFalse(server.WEBSITE_ACTIVITY_GRANTS)
  with patch.object(server,'website_activity_fetch',return_value=sample_report()):self.assertEqual(self.report()[0],200)
  bad=sample_report();bad['totals']['views']=-1
  with patch.object(server,'website_activity_fetch',return_value=bad):self.assertEqual(self.report()[0],503)
 def test_permission_registered_and_safe_date_boundaries(self):
  self.assertIn('view_website_activity',server.PERMISSIONS)
  self.assertIn('view_website_activity',server.OFFICE_ACCESS_PERMISSIONS)
  with self.assertRaises(server.Problem):server.website_activity_query(parse_qs('start=2026-01-01&start=2026-02-01&end=2026-12-01'))
  self.assertEqual(server.website_activity_query(parse_qs('start=2024-01-01&end=2024-12-31'))['offset'],0)
  self.assertIsNone(server.WebsiteActivityNoRedirect().redirect_request(None,None,302,'',{},'https://example.com'))

if __name__=='__main__':unittest.main()
