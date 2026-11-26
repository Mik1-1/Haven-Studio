import io, tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import textures, geometry
from test_app import app
from test_geometry import XML

class V09(unittest.TestCase):
 def test_dds_mips(self):
  for fmt in ('DXT1','DXT3','DXT5'):
   chunks=[];header=None
   for i in range(4):
    b=io.BytesIO();Image.new('RGBA',(8>>i,8>>i),'red').save(b,format='DDS',pixel_format=fmt);raw=b.getvalue();header=bytearray(raw[:128]) if i==0 else header;chunks.append(raw[128:])
   struct.pack_into('<I',header,28,4);original=bytes(header)+b''.join(chunks);new=textures.replace_dds(original,Image.new('RGBA',(8,8),'blue'));self.assertEqual(len(new),len(original));self.assertEqual(textures.dds_info(new),(8,8,4,fmt.encode()));self.assertGreater(Image.open(io.BytesIO(new)).convert('RGB').getpixel((0,0))[2],200)
 def test_dds_reject_resize(self):
  b=io.BytesIO();Image.new('RGBA',(8,8)).save(b,format='DDS',pixel_format='DXT5')
  with self.assertRaises(ValueError):textures.replace_dds(b.getvalue(),Image.new('RGBA',(4,4)))
 def test_xml_dictionary(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'car').mkdir();Image.new('RGBA',(4,4)).save(p/'car'/'sign.dds',pixel_format='DXT5');(p/'car.ytd.xml').write_text('<TextureDictionary><Item><Name>sign</Name><FileName>sign.dds</FileName><Format>D3DFMT_DXT5</Format><MipLevels value="1"/></Item></TextureDictionary>');_,items=textures.entries(p);self.assertEqual(items[0]['name'],'sign');self.assertEqual(items[0]['mips'],1)
 def test_thumb_cache_and_normals(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);f=p/'a.xml';f.write_text(XML);mesh=geometry.mesh_xml(f);self.assertEqual(mesh['groups'][0]['normals'][0],[0,1,0]);self.assertEqual(geometry.thumbnail_bytes(mesh,p/'cache'),geometry.thumbnail_bytes(mesh,p/'cache'))
 @patch('app.public_json',return_value={'topics':[{'id':123,'title':'[FREE] Example','tags':['car','free']}]})
 def test_free_search(self,mock):
  r=app.search('', 'Cfx.re','free');self.assertEqual(mock.call_count,3);self.assertEqual(sum(x['url'].endswith('/123') for x in r['items']),1);self.assertTrue(any(x['tags']=='car free' for x in r['items']))
if __name__=='__main__':unittest.main()
