import io,struct,tempfile,unittest
from pathlib import Path
from PIL import Image
import numpy as np
import bc7,textures,persistent
from test_app import app,fixture

class V018(unittest.TestCase):
 def test_bc7_mips_and_alpha(self):
  im=Image.new('RGBA',(8,8),(214,40,100,110));b=io.BytesIO();im.save(b,format='DDS',pixel_format='BC3');h=bytearray(b.getvalue()[:148]);struct.pack_into('<I',h,128,98);struct.pack_into('<I',h,140,1);struct.pack_into('<I',h,28,4)
  raw=bytes(h)+b''.join(bc7.encode(im.resize((8>>i,8>>i))) for i in range(4));new=textures.replace_dds(raw,Image.new('RGBA',(8,8),(10,180,220,120)))
  self.assertEqual(len(raw),len(new));self.assertEqual(raw[:148],new[:148]);self.assertEqual(Image.open(io.BytesIO(new)).convert('RGBA').getpixel((0,0)),(10,180,220,120))
 def test_bc7_gradient(self):
  a=np.array([[[x*60+y*2,x*40,20,255-x*50] for x in range(4)] for y in range(4)],dtype=np.uint8);im=Image.fromarray(a);b=io.BytesIO();im.save(b,format='DDS',pixel_format='BC3');h=bytearray(b.getvalue()[:148]);struct.pack_into('<I',h,128,98);r=np.array(Image.open(io.BytesIO(h+bc7.encode(im))).convert('RGBA'));self.assertLess(np.abs(r.astype(int)-a.astype(int)).mean(),8)
 def test_bgra(self):
  b=io.BytesIO();Image.new('RGBA',(4,4),'red').save(b,format='DDS');raw=b.getvalue();new=textures.replace_dds(raw,Image.new('RGBA',(4,4),(14,30,87,160)));self.assertEqual(Image.open(io.BytesIO(new)).convert('RGBA').getpixel((0,0)),(14,30,87,160));self.assertEqual(len(raw),len(new))
 def test_a8(self):
  b=io.BytesIO();Image.new('RGBA',(4,4),'red').save(b,format='DDS');h=bytearray(b.getvalue()[:128]);struct.pack_into('<I',h,20,4);struct.pack_into('<II4xI',h,76,32,2,8);struct.pack_into('<4I',h,92,0,0,0,255);raw=bytes(h)+bytes(16);new=textures.replace_dds(raw,Image.new('RGBA',(4,4),(14,30,87,160)));self.assertEqual(new[128:],bytes([160])*16)
 def test_migration(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);old=root/'previous';home=root/'home';(old/'workspace/projects/a').mkdir(parents=True);(old/'workspace/projects/a/info.json').write_text('old');(old/'workspace/cfg.txt').write_text('server');eng=old/'vendor/codewalker';eng.mkdir(parents=True);(eng/'codewalker-cli.exe').write_bytes(b'test');(eng/'haven-install.json').write_text('{}');persistent.migrate(old,home);self.assertEqual((home/'workspace/projects/a/info.json').read_text(),'old');self.assertTrue((home/'vendor/codewalker/codewalker-cli.exe').is_file());(home/'workspace/projects/a/info.json').write_text('new');persistent.migrate(old,home);self.assertEqual((home/'workspace/projects/a/info.json').read_text(),'new');self.assertEqual((old/'workspace/projects/a/info.json').read_text(),'old')
 def test_draft_prevents_install(self):
  p=app.import_zip(fixture(),'draft.zip')[0];b=io.BytesIO();Image.new('RGBA',(4,4),'red').save(b,format='PNG');d=app.store_draft(p['id'],p['textures'][0],0,b.getvalue());self.assertEqual(d.read_bytes(),b.getvalue());self.assertEqual(len(app.pending_drafts(p['id'])),1)
  with self.assertRaisesRegex(ValueError,'pendientes'):app.install(p['id'],'','car',True)
  d.unlink();self.assertFalse(app.pending_drafts(p['id']))
