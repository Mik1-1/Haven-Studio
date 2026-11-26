import io, tempfile, unittest
from pathlib import Path
from PIL import Image
import geometry,textures
from test_app import app
from test_geometry import XML
class V011(unittest.TestCase):
 def test_hashes(self):
  s=XML.replace('vehicle_paint','hash_%08x'%geometry.joaat('vehicle_paint3.sps')).replace('DiffuseSampler','hash_%08x'%geometry.joaat('DiffuseSampler2'))
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/'a.xml';f.write_text(s);g=geometry.mesh_xml(f)['groups'][0];self.assertEqual(g['shader'],'vehicle_paint3.sps');self.assertEqual(g['textures'][0]['parameter'],'DiffuseSampler2')
 def test_paint_indices(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'carvariations.meta').write_text('<CVehicleModelInfoVariation><variationData><Item><modelName>car</modelName><colors><Item><indices>0 0 0 156</indices></Item></colors></Item></variationData></CVehicleModelInfoVariation>');self.assertEqual(app.vehicle_paint_indices(p,'CAR'),[0,0]);self.assertEqual(app.vehicle_paint_indices(p,'other'),[])
 def test_expand_blank(self):
  b=io.BytesIO();Image.new('RGBA',(4,4)).save(b,format='DDS',pixel_format='DXT5');raw=b.getvalue();im=Image.new('RGBA',(1024,1024),'red');res=textures.expand_blank_dds(raw,im);self.assertEqual(textures.dds_info(res),(1024,1024,11,b'DXT5'));self.assertEqual(len(res),128+sum(((max(1,1024>>i)+3)//4)**2*16 for i in range(11)));self.assertEqual(Image.open(io.BytesIO(res)).getpixel((0,0)),(255,0,0,255))
  with self.assertRaises(ValueError):textures.expand_blank_dds(raw,Image.new('RGBA',(512,512)))
  b=io.BytesIO();Image.new('RGBA',(4,4),'red').save(b,format='DDS',pixel_format='DXT5')
  with self.assertRaises(ValueError):textures.expand_blank_dds(b.getvalue(),im)
