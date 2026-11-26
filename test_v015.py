import io, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from test_app import app,fixture

def replace_manifest(text,extra=None):
 b=io.BytesIO(); original=fixture(extra)
 with zipfile.ZipFile(original) as z,zipfile.ZipFile(b,'w') as out:
  for i in z.infolist():out.writestr(i.filename,text if i.filename.endswith('fxmanifest.lua') else z.read(i))
 b.seek(0);return b

class V015(unittest.TestCase):
 def test_escrow_ignore_not_protection(self):
  p=app.import_zip(replace_manifest("fx_version 'cerulean'\nescrow_ignore {'stream/*.ytd'}\ndependency '/assetpacks'\n"),'car.zip')[0]
  self.assertFalse(p['errors']);self.assertIn("dependency '/assetpacks'",p['manifest']);self.assertTrue(any('escrow_ignore' in w for w in p['warnings']))
  with patch('app.defender_scan',return_value=True):self.assertEqual(app.scan_resource(p['id'])['status'],'clean')
 def test_build_requirements(self):
  p=app.import_zip(replace_manifest("dependencies { '/gameBuild:3095', '/onesync' }\n"),'car.zip')[0];self.assertFalse(p['errors']);self.assertIn("dependency '/gameBuild:3095'",p['manifest']);self.assertIn("dependency '/onesync'",p['manifest'])
 def test_scripts_not_copied_or_installable(self):
  p=app.import_zip(replace_manifest("client_script 'client.lua'",{'demo_car/client.lua':'print(1)'}),'car.zip')[0];self.assertTrue(p['errors']);self.assertFalse((app.project(p['id'])/'resource/client.lua').exists());self.assertNotIn('client_script',p['manifest'])
 def test_arbitrary_dependency_blocked(self):
  p=app.import_zip(replace_manifest("dependency 'some_resource'"),'car.zip')[0];self.assertTrue(p['errors']);self.assertNotIn('some_resource',p['manifest'])
 def test_actual_escrow_marker_blocks(self):
  p=app.import_zip(replace_manifest("escrow_ignore {'stream/*.ytd'}",{'demo_car/.fxap':b'encrypted'}),'car.zip')[0];self.assertTrue(p['errors']);self.assertRaises(ValueError,app.require_unprotected,app.project(p['id']))
 def test_tuning_static_assets(self):
  p=app.import_zip(fixture({'demo_car/stream/haven_part.ydr':b'RSC7'+bytes(64)}),'car.zip')[0];self.assertFalse(p['errors']);self.assertTrue((app.project(p['id'])/'resource/stream/haven_part.ydr').exists())
 def test_bad_tuning_header(self):
  p=app.import_zip(fixture({'demo_car/stream/haven_part.ydr':b'bad'}),'car.zip')[0];self.assertTrue(p['errors'])
 @patch('app.public_json',return_value={'topics':[{'id':4321,'title':'[FREE] Police Car','tags':['car','free']}]})
 def test_page(self,api):
  r=app.search('', 'Cfx.re','free',2);self.assertTrue(r['has_more']);self.assertEqual(len(r['items']),1);self.assertTrue(all('page=2' in c.args[0] for c in api.call_args_list))
 @patch('app.public_json',return_value={'title':'[FREE] Car','tags':['car','free','escrow'],'post_stream':{'posts':[{'cooked':'<a href="/uploads/car.zip">zip</a>'}]}})
 def test_protected_topic(self,api):
  self.assertTrue(app.topic_info('https://forum.cfx.re/t/123')['protected']);self.assertRaisesRegex(ValueError,'Escrow',app.auto_cfx,'https://forum.cfx.re/t/123')
 def test_warning_handling(self):
  text=fixture();b=io.BytesIO()
  with zipfile.ZipFile(text) as z,zipfile.ZipFile(b,'w') as out:
   for i in z.infolist():out.writestr(i.filename,z.read(i).replace(b'<handlingId>HAVEN_TEST',b'<handlingId>POLICEOLD2'))
  b.seek(0);p=app.import_zip(b,'car.zip')[0];self.assertFalse(p['errors']);self.assertTrue(any('POLICEOLD2' in w for w in p['warnings']))
