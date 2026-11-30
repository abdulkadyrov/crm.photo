import json,uuid,unittest
from concurrent.futures import ThreadPoolExecutor
from test_cloud import app,request
import parent_mutations,public_schools
ORIGIN='https://zakaz.khanzama.ru'
class Schools(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  with app.db() as c:
   for pid in ['public-school-test','public-school-other','public-school-closed']:
    parent_mutations.write_record(c,'projects',pid,pid,{'id':pid,'name':'School','contactName':'PRIVATE','teacherPhone':'PRIVATE','studioStatus':'archived' if pid.endswith('closed') else 'active'})
 def req(self,pid,name,key=None):return request('/public/schools/'+pid+'/classes','POST',{'name':name,'requestKey':key or str(uuid.uuid4())},origin=ORIGIN)
 def test_catalog_available_before_any_class_and_private_fields_excluded(self):
  r=request('/public/schools/public-school-other');self.assertEqual(r['status'],200,r);self.assertIn('catalog',r['data']);self.assertNotIn('contactName',r['data']['school']);self.assertNotIn('teacherPhone',r['data']['school'])
 def test_normalized_duplicates_and_receipts(self):
  key=str(uuid.uuid4());first=self.req('public-school-test','7 А',key);self.assertEqual(first['status'],200,first)
  second=self.req('public-school-test','7-a');self.assertEqual(first['data']['class']['id'],second['data']['class']['id']);self.assertTrue(second['data']['existing'])
  self.assertEqual(self.req('public-school-test','7 А',key)['data'],first['data'])
  self.assertEqual(self.req('public-school-test','8Б',key)['status'],409)
  self.assertNotEqual(self.req('public-school-other','7А')['data']['class']['id'],first['data']['class']['id'])
 def test_concurrent_parents_create_only_one_class(self):
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda name:self.req('public-school-test',name),['9 Б','9-Б']))
  self.assertTrue(all(r['status']==200 for r in results),results)
  self.assertEqual(results[0]['data']['class']['id'],results[1]['data']['class']['id'])
 def test_closed_school_and_cross_origin_rejected(self):
  self.assertEqual(request('/public/schools/public-school-closed')['status'],404)
  self.assertEqual(self.req('public-school-closed','1А')['status'],404)
  self.assertEqual(request('/public/schools/public-school-test/classes','POST',{'name':'1А','requestKey':str(uuid.uuid4())},origin='https://evil.example')['status'],403)
