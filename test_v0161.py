import unittest
from test_app import app,fixture
from test_v015 import replace_manifest
class V0161(unittest.TestCase):
 def test_nested_labels(self):
  p=app.import_zip(replace_manifest("client_scripts {'meta/nkbuffalos/vehicle_names.lua', 'labels.lua'}",{'demo_car/meta/nkbuffalos/vehicle_names.lua':"AddTextEntry('TEST','Test')",'demo_car/labels.lua':"AddTextEntry('OTHER','Other')"}),'car.zip')[0]
  self.assertFalse(p['errors']); self.assertNotIn('client_script',p['manifest']);self.assertFalse(list((app.project(p['id'])/'resource').rglob('vehicle_names.lua')))
 def test_unsafe_label(self):
  p=app.import_zip(replace_manifest("client_script 'meta/vehicle_names.lua'",{'demo_car/meta/vehicle_names.lua':"AddTextEntry('TEST','Test'); print(1)"}),'car.zip')[0];self.assertTrue(p['errors'])
 def test_tuning_references(self):
  p=app.import_zip(fixture({'demo_car/stream/haven_test_bonnet_1.yft':b'RSC7'+bytes(64),'demo_car/data/carcols.meta':'<CVehicleModelInfoVarGlobal><Kits><Item><visibleMods><Item><modelName>haven_test_bonnet_1</modelName></Item></visibleMods></Item></Kits></CVehicleModelInfoVarGlobal>'}),'car.zip')[0]
  self.assertEqual(p['models'],['haven_test']);self.assertEqual(p['tuning_parts'],['haven_test_bonnet_1']);self.assertEqual(len(p['vehicles']),1);self.assertTrue((app.project(p['id'])/'resource/stream/haven_test_bonnet_1.yft').exists())
 def test_unknown_aggregated(self):
  p=app.import_zip(fixture({'demo_car/stream/part_a.yft':b'RSC7'+bytes(64),'demo_car/stream/part_b.yft':b'RSC7'+bytes(64)}),'car.zip')[0];self.assertEqual(len([w for w in p['warnings'] if 'no declarados' in w]),1)
