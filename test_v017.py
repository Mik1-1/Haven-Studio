import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from test_app import app,fixture
from test_v015 import replace_manifest

class V017(unittest.TestCase):
 def test_static_install_fallback(self):
  p=app.import_zip(replace_manifest("client_script 'car_names.lua'",{'demo_car/car_names.lua':'print(1)','demo_car/carcols.meta':'<CVehicleModelInfoVarGlobal><Kits></wrong></CVehicleModelInfoVarGlobal>','demo_car/carvariations.meta':'<CVehicleModelInfoVariation />'}),'broken.zip')[0]
  self.assertTrue(p['errors']);self.assertIsNotNone(p['basic_plan']);self.assertEqual(len(p['basic_plan']['omit']),2)
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'resources').mkdir();cfg=root/'server.cfg';cfg.write_text('# original\n')
   with self.assertRaises(ValueError):app.install(p['id'],str(cfg),'safe_car',True)
   with patch('app.defender_scan',return_value=True) as scan:
    r=app.install(p['id'],str(cfg),'safe_car',True,True);scan.assert_called_once()
   dest=Path(r['destination']);self.assertTrue((dest/'stream/haven_test.yft').is_file());self.assertFalse(list(dest.rglob('carcols.meta')));self.assertFalse(list(dest.rglob('carvariations.meta')));self.assertNotIn('client_script',(dest/'fxmanifest.lua').read_text());self.assertIn('ensure safe_car',cfg.read_text());self.assertTrue(list((app.project(p['id'])/'resource').rglob('carcols.meta')))
 def test_defender_fails_closed_on_basic(self):
  p=app.import_zip(fixture({'demo_car/car_names.lua':'print(1)'}),'broken.zip')[0]
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'resources').mkdir();cfg=root/'server.cfg';cfg.write_text('# original\n')
   with patch('app.defender_scan',side_effect=ValueError('Threat')):
    with self.assertRaises(ValueError):app.install(p['id'],str(cfg),'safe_car',True,True)
   self.assertEqual(cfg.read_text(),'# original\n');self.assertFalse((root/'resources/[haven]').exists())
 def test_invalid_essential_meta_blocked(self):
  p=app.import_zip(fixture({'demo_car/extra/vehicles.meta':'<broken>'}),'broken.zip')[0];self.assertIsNone(p['basic_plan'])
 def test_protected_blocked(self):
  p=app.import_zip(fixture({'demo_car/.fxap':b'protected','demo_car/client.lua':'print(1)'}),'broken.zip')[0];self.assertIsNone(p['basic_plan'])
 def test_dependency_blocked(self):
  p=app.import_zip(replace_manifest("dependency 'unknown_resource'\nclient_script 'client.lua'",{'demo_car/client.lua':'print(1)'}),'broken.zip')[0];self.assertIsNone(p['basic_plan'])
