import unittest,io,zipfile
from test_app import app,fixture
from test_v015 import replace_manifest
class V016(unittest.TestCase):
 def test_label_script_omitted(self):
  p=app.import_zip(replace_manifest("client_script 'car_names.lua'",{'demo_car/car_names.lua':"Citizen.CreateThread(function()\nAddTextEntry('HAVEN_TEST','Haven Test')\nend)"}),'car.zip')[0]
  self.assertFalse(p['errors']);self.assertNotIn('client_script',p['manifest']);self.assertTrue(any('car_names' in w for w in p['warnings']))
 def test_label_script_with_other_code_blocked(self):
  p=app.import_zip(replace_manifest("client_script 'car_names.lua'",{'demo_car/car_names.lua':"AddTextEntry('CAR','Car'); print(1)"}),'car.zip')[0];self.assertTrue(p['errors'])
 def test_other_script_still_blocked(self):
  p=app.import_zip(replace_manifest("client_script 'car_names.lua'\nclient_script 'other.lua'",{'demo_car/car_names.lua':"AddTextEntry('CAR','Car')",'demo_car/other.lua':'print(1)'}),'car.zip')[0];self.assertTrue(p['errors'])
 def test_invalid_meta_dedup(self):
  p=app.import_zip(fixture({'demo_car/carcols.meta':'<bad>'}),'car.zip')[0];self.assertEqual(len([x for x in p['errors'] if 'META XML' in x]),1);self.assertIn('línea',p['errors'][0])
