import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import textures
from test_app import app,fixture
from test_geometry import XML
import geometry
class Diagnostic(unittest.TestCase):
 def test_partial_dds(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'car').mkdir();Image.new('RGBA',(4,4)).save(p/'car'/'sign.dds',pixel_format='DXT5')
   (p/'car.ytd.xml').write_text('<TextureDictionary><Item><Name>missing</Name><FileName>missing.dds</FileName></Item><Item><Name>sign</Name><FileName>car/sign.dds</FileName></Item></TextureDictionary>')
   _,items=textures.entries(p,strict=False);self.assertEqual(len(items),2);self.assertTrue(items[0]['error']);self.assertEqual(items[1]['index'],1);self.assertEqual(items[1]['path'],p/'car'/'sign.dds')
   with self.assertRaises(ValueError):textures.entries(p)
 def test_material_diagnostic(self):
  pr=app.import_zip(fixture(),'diag.zip')[0]
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/'model.xml';f.write_text(XML);m=geometry.mesh_xml(f)
   with patch('app.model_geometry',return_value=m),patch('app.cwtextures.export',side_effect=ValueError('DDS missing')):
    r=app.material_report(pr['id'],'haven_test');self.assertEqual(r['dictionaries'][0]['error'],'DDS missing');self.assertEqual(r['matched'],{});self.assertIn('TexCoord1',r['groups'][0]['uv_channels'])
   with patch('app.model_geometry',return_value=m),patch('app.cwtextures.export',return_value=(f,[{'name':'body_sign','index':0,'error':'missing','format':'DXT5','path':None},{'name':'body_sign','index':1,'error':'','format':'DXT5','path':f}])),patch('app.game_textures.png_ref',return_value={'preview_id':'test'}):
    r=app.material_report(pr['id'],'haven_test');self.assertEqual(r['matched']['body_sign']['index'],1)
if __name__=='__main__':unittest.main()
