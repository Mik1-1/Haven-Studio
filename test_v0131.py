import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import legacy_ytd,textures

class V0131(unittest.TestCase):
 def test_real_recovery(self):
  z=Path('/mnt/data/umbuf4bb.zip')
  if not z.exists():self.skipTest('Vehículo de prueba no distribuido')
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);f=p/'car.ytd'
   f.write_bytes(zipfile.ZipFile(z).read('umbuf4bb/stream/umbuf4bb.ytd'));before=f.read_bytes()
   reader=legacy_ytd.LegacyYtd(f);self.assertEqual(len(reader.names),32)
   raw=reader.bgra_dds('westin_n');im=Image.open(io.BytesIO(raw));self.assertEqual(im.size,(256,128));self.assertEqual(im.getchannel('A').getextrema(),(255,255));self.assertEqual(textures.dds_info(raw)[2],9)
   with self.assertRaises(ValueError):reader.bgra_dds('whelen_ion')
   folder=p/'xml';folder.mkdir();(folder/'car').mkdir();(folder/'car'/'other.dds').write_bytes(raw)
   (folder/'car.ytd.xml').write_text('<TextureDictionary><Item><Name>westin_n</Name><FileName>westin_n.dds</FileName><Format>D3DFMT_A8R8G8B8</Format><Width value="256"/><Height value="128"/><MipLevels value="9"/></Item><Item><Name>other</Name><FileName>other.dds</FileName></Item></TextureDictionary>')
   _,items=textures.recover_missing(folder,f,p/'recover');self.assertTrue(items[0]['recovered']);self.assertFalse(items[0]['error']);self.assertEqual(items[0]['path'].read_bytes(),raw);self.assertFalse((folder/'car'/'westin_n.dds').exists())
   _,stage=textures.restore_stage(folder,items);self.assertEqual(stage[0]['path'].read_bytes(),raw);self.assertEqual(f.read_bytes(),before)
 def test_invalid_resource(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'bad.ytd';p.write_bytes(b'RSC7'+b'\0'*20)
   with self.assertRaises(ValueError):legacy_ytd.LegacyYtd(p)
 def test_diagnostic_count(self):
  p=Path('/mnt/data/Markdown pegado.md')
  if not p.exists():self.skipTest('Diagnóstico de usuario no distribuido')
  s=p.read_text(encoding='utf-8-sig');r=json.loads(s[s.index('{'):s.rindex('}')+1]);self.assertEqual(len(r['matched']),55);self.assertEqual(set(r['missing']),{'whelen_ion','whelen_ion_n','whelen_ion_s','westin_n'});self.assertFalse(r['shared_errors'])
