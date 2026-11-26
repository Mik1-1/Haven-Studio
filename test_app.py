import io, os, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
TEMP=tempfile.TemporaryDirectory();os.environ['HAVEN_DATA']=TEMP.name+'/workspace'
import app

def fixture(extra=None):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  # These are synthetic headers only, NOT real FiveM models.
  z.writestr('demo_car/stream/haven_test.yft',b'RSC7'+b'\0'*64)
  z.writestr('demo_car/stream/haven_test.ytd',b'RSC7'+b'\0'*64)
  z.writestr('demo_car/data/vehicles.meta','<CVehicleModelInfo__InitDataList><InitDatas><Item><modelName>haven_test</modelName><txdName>haven_test</txdName><handlingId>HAVEN_TEST</handlingId></Item></InitDatas></CVehicleModelInfo__InitDataList>')
  z.writestr('demo_car/data/handling.meta','<CHandlingDataMgr><HandlingData><Item><handlingName>HAVEN_TEST</handlingName></Item></HandlingData></CHandlingDataMgr>')
  z.writestr('demo_car/fxmanifest.lua',"fx_version 'cerulean'\ngame 'gta5'\n")
  for k,v in (extra or {}).items():z.writestr(k,v)
 b.seek(0);return b

class TestHaven(unittest.TestCase):
 @patch("app.scan_resource",return_value={"status":"clean"})
 def test_import_install(self, mock_scan):
  p=app.import_zip(fixture(),'demo.zip')[0];self.assertEqual(p['models'],['haven_test']);self.assertFalse(p['errors']);self.assertIn('VEHICLE_METADATA_FILE',p['manifest']);self.assertIn('HANDLING_FILE',p['manifest'])
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'resources').mkdir();cfg=root/'server.cfg';original=b'# demo config\r\n';cfg.write_bytes(original)
   with self.assertRaises(ValueError):app.install(p['id'],str(cfg),'test_resource',False)
   r=app.install(p['id'],str(cfg),'test_resource',True);self.assertTrue((Path(r['destination'])/'stream/haven_test.yft').exists());self.assertIn(b'ensure test_resource',cfg.read_bytes());self.assertEqual((app.BACKUPS/r['backup']/'server.cfg').read_bytes(),original)
   with self.assertRaises(ValueError):app.install(p['id'],str(cfg),'test_resource',True)
   with self.assertRaises(ValueError):app.install(p['id'],str(cfg),'other_resource',True)
 def test_archive_escape(self):
  with self.assertRaises(ValueError):app.import_zip(fixture({'../outside.txt':'no'}),'evil.zip')
 def test_script_blocked(self):
  p=app.import_zip(fixture({'demo_car/server.lua':'print(1)'}),'script.zip')[0];self.assertTrue(p['errors'])
 def test_missing_model(self):
  p=app.import_zip(fixture({'demo_car/data/extra.meta':'<CVehicleModelInfo__InitDataList><InitDatas><Item><modelName>missing</modelName></Item></InitDatas></CVehicleModelInfo__InitDataList>'}),'missing.zip')[0];self.assertTrue(any('sin YFT' in x for x in p['errors']))
 def test_defender_unavailable_blocks(self):
  p=app.import_zip(fixture(),"demo.zip")[0]
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/"resources").mkdir();cfg=root/"server.cfg";cfg.write_text("# test")
   with patch("app.scan_resource",side_effect=ValueError("Defender no disponible")):
    with self.assertRaises(ValueError):app.install(p["id"],str(cfg),"test_resource",True)
   self.assertFalse((root/"resources"/"[haven]").exists())
 def test_filter(self):
  self.assertTrue(all(x["source"]=="Cfx.re" for x in app.search("","Cfx.re")["items"]))
  self.assertFalse(app.search("","GTA5-Mods")["items"])
 def test_pack_texture_selection(self):
  p=app.import_zip(fixture({'demo_car/stream/second.yft':b'RSC7'+b'0'*64,'demo_car/stream/second.ytd':b'RSC7'+b'0'*64,'demo_car/stream/haven_test_hi.ytd':b'RSC7'+b'0'*64}),'pack.zip')[0]
  self.assertEqual(len(p['vehicle_textures']['haven_test']),2)
  self.assertEqual(len(p['vehicle_textures']['second']),1)
 @patch('app.public_json')
 def test_cfx_links(self,mock):
  mock.return_value={'post_stream':{'posts':[{'cooked':'<img class="emoji" src="/emoji.png"><img src="/car.jpg"><a href="https://forum.cfx.re/uploads/car.zip">ZIP</a><a href="https://example.org/page">Other</a>'}]}}
  r=app.topic_info('https://forum.cfx.re/t/car/123');self.assertEqual(r['image'],'https://forum.cfx.re/car.jpg');self.assertEqual(r['links'],['https://forum.cfx.re/uploads/car.zip']);self.assertTrue(app.cfx_zip_allowed(r['links'][0]));self.assertFalse(app.cfx_zip_allowed('https://forum.cfx.re.evil.org/car.zip'))
 def test_catalog(self):
  self.assertGreaterEqual(len(app.search('')['items']),5)
if __name__=='__main__':unittest.main(verbosity=2)
