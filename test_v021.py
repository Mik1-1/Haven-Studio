import io,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from test_app import app,fixture
import geometry,textures

def group(shader,param='DiffuseSampler2',name='blank',uv=True):
 return {'shader':shader,'textures':[{'parameter':param,'texture':name}],'uvs':{'TexCoord1':[[0,0],[1,0],[0,1]]} if uv else {}}
def png():
 b=io.BytesIO();Image.new('RGBA',(1024,1024),(60,90,180,180)).save(b,format='PNG');return b.getvalue()

class V021(unittest.TestCase):
 def test_livery_shader_variants(self):
  for n in (3,4,6,7):
   with self.subTest(n=n):self.assertEqual(geometry.blank_usage({'groups':[group(f'vehicle_paint{n}.sps')]})['liveries'],1)
  self.assertEqual(geometry.blank_usage({'groups':[group('vehicle_paint1','LiverySampler')]})['liveries'],1)
  self.assertEqual(geometry.blank_usage({'groups':[group('vehicle_mesh','DiffuseSampler'),group('vehicle_paint3','SpecSampler')]})['liveries'],0)
  self.assertEqual(geometry.blank_usage({'groups':[group('vehicle_paint3',uv=False)]})['liveries'],0)
 def test_draft_recovered_and_mixed_references(self):
  p=app.import_zip(fixture(),'coquette-synthetic.zip')[0];pid=p['id'];file=p['textures'][0];raw=png();d=app.store_draft(pid,file,0,raw,True,'haven_test')
  mesh={'groups':[group('vehicle_paint4.sps'),group('vehicle_mesh.sps','DiffuseSampler')]}
  with patch('app.model_geometry',return_value=mesh),patch('app.ytd_list',return_value=[{'name':'blank'}]),patch('app.ytd_save',return_value={'message':'saved'}) as save:
   result=app.commit_draft(pid,d)
  self.assertIn('warning',result);save.assert_called_once_with(app.texture_path(pid,file),0,raw,allow_expand=True);self.assertFalse(d.exists());self.assertFalse(d.with_suffix('.json').exists())
 def test_invalid_reference_keeps_draft(self):
  p=app.import_zip(fixture(),'reject.zip')[0];pid=p['id'];file=p['textures'][0];d=app.store_draft(pid,file,0,png(),True,'haven_test')
  with patch('app.model_geometry',return_value={'groups':[group('vehicle_mesh.sps','DiffuseSampler')]}),patch('app.ytd_list',return_value=[{'name':'blank'}]),patch('app.ytd_save') as save:
   with self.assertRaisesRegex(ValueError,'ranura de decoración'):app.commit_project_drafts(pid)
  save.assert_not_called();self.assertTrue(d.exists())
 def test_wrong_dictionary_or_texture_rejected(self):
  p=app.import_zip(fixture(),'reject2.zip')[0];pid=p['id'];file=p['textures'][0]
  with self.assertRaisesRegex(ValueError,'no pertenece'):app.validate_blank_usage(pid,file,0,'missing')
  with patch('app.ytd_list',return_value=[{'name':'other'}]):
   with self.assertRaisesRegex(ValueError,'solo se permite'):app.validate_blank_usage(pid,file,0,'haven_test')
 def test_flush_all_drafts_and_block_if_one_fails(self):
  p=app.import_zip(fixture(),'drafts.zip')[0];pid=p['id'];file=p['textures'][0]
  d1=app.store_draft(pid,file,0,png());d2=app.store_draft(pid,file,1,png())
  with patch('app.ytd_save',side_effect=[{'message':'saved'},ValueError('broken')]):
   with self.assertRaisesRegex(ValueError,'Guardados 1 borradores'):app.commit_project_drafts(pid)
  self.assertEqual(len(app.pending_drafts(pid)),1)
  with patch('app.ytd_save',return_value={'message':'saved'}):self.assertEqual(app.commit_project_drafts(pid)['saved'],1)
  self.assertFalse(app.pending_drafts(pid))
 def test_update_same_resource_with_backup(self):
  p=app.import_zip(fixture(),'update.zip')[0];pid=p['id']
  with tempfile.TemporaryDirectory() as td,patch('app.scan_resource',return_value={'status':'clean'}):
   root=Path(td);(root/'resources').mkdir();cfg=root/'server.cfg';cfg.write_text('# original\n')
   r=app.install(pid,str(cfg),'car',True);dest=Path(r['destination']);f=dest/'stream/haven_test.ytd';before=f.read_bytes()
   source=app.texture_path(pid,p['textures'][0]);source.write_bytes(b'RSC7'+b'new data');r2=app.install(pid,str(cfg),'car',True,update=True)
   self.assertTrue(r2['updated']);self.assertEqual(f.read_bytes(),source.read_bytes());self.assertEqual((app.BACKUPS/r2['backup']/'previous-resource/stream/haven_test.ytd').read_bytes(),before);self.assertEqual(cfg.read_text().count('ensure car'),1)
   q=app.import_zip(fixture(),'other.zip')[0]
   with self.assertRaisesRegex(ValueError,'mismo proyecto'):app.install(q['id'],str(cfg),'car',True,update=True)
 def test_update_rollback(self):
  p=app.import_zip(fixture(),'update.zip')[0];pid=p['id']
  with tempfile.TemporaryDirectory() as td,patch('app.scan_resource',return_value={'status':'clean'}):
   root=Path(td);(root/'resources').mkdir();cfg=root/'server.cfg';cfg.write_text('# original\n');r=app.install(pid,str(cfg),'car',True);dest=Path(r['destination']);f=dest/'stream/haven_test.ytd';before=f.read_bytes();cfg.write_text('# deleted ensure\n')
   source=app.texture_path(pid,p['textures'][0]);source.write_bytes(b'RSC7'+b'new data');real_replace=app.os.replace
   def replace(src,dst):
    if Path(dst)==cfg:raise OSError('simulated write failure')
    return real_replace(src,dst)
   with patch('app.os.replace',side_effect=replace):
    with self.assertRaises(OSError):app.install(pid,str(cfg),'car',True,update=True)
   self.assertEqual(f.read_bytes(),before);self.assertEqual(cfg.read_text(),'# deleted ensure\n')
 def test_expand_more_rgba_formats(self):
  for fmt in ('DXT3','DXT5',None):
   with self.subTest(fmt=fmt):
    b=io.BytesIO();Image.new('RGBA',(4,4),(0,0,0,0)).save(b,format='DDS',**({'pixel_format':fmt} if fmt else {}));raw=b.getvalue()
    edited=textures.expand_blank_dds(raw,Image.new('RGBA',(1024,1024),(0,255,0,255)))
    self.assertEqual(textures.dds_info(edited),(1024,1024,11,textures.dds_info(raw)[3]));self.assertEqual(Image.open(io.BytesIO(edited)).convert('RGBA').getpixel((0,0)),(0,255,0,255))
 def test_expanded_save_roundtrip_mock_engine(self):
  import shutil
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);src=root/'original';src.mkdir();cache=root/'cache';cache.mkdir();backups=root/'backup';backups.mkdir();f=root/'car.ytd';f.write_bytes(b'original')
   Image.new('RGBA',(4,4)).save(src/'blank.dds',format='DDS',pixel_format='DXT5')
   Image.new('RGBA',(4,4),'red').save(src/'other.dds',format='DDS',pixel_format='DXT5')
   xml=src/'car.ytd.xml';xml.write_text('<TextureDictionary>'+''.join(f'<Item><Name>{n}</Name><FileName>{n}.dds</FileName><Format>D3DFMT_DXT5</Format><Width value="4"/><Height value="4"/><MipLevels value="1"/></Item>' for n in ('blank','other'))+'</TextureDictionary>')
   original_other=(src/'other.dds').read_bytes();reconstructed=root/'reconstructed'
   def run(cli,kind,cmd,inp,out):
    if cmd=='import':shutil.copytree(inp.parent,reconstructed);out.write_bytes(b'reconstructed')
    else:shutil.copytree(reconstructed,out)
   with patch('textures.export',return_value=textures.entries(src)),patch('textures.run',side_effect=run):
    result=textures.save(f,0,png(),'mock',cache,backups,allow_expand=True)
   self.assertEqual(f.read_bytes(),b'reconstructed');self.assertEqual(Path(result['backup']).read_bytes(),b'original');self.assertEqual((reconstructed/'other.dds').read_bytes(),original_other);self.assertEqual(textures.dds_info((reconstructed/'blank.dds').read_bytes())[:3],(1024,1024,11))
