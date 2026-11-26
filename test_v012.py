import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import geometry,game_textures
from test_app import app
from test_geometry import XML

class V012(unittest.TestCase):
 def test_parent_chain_and_cycle(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'vehicles.meta').write_text('<Root><InitDatas><Item><modelName>car</modelName><txdName>car_tex</txdName></Item></InitDatas><txdRelationships><Item><child>car_tex</child><parent>interior</parent></Item><Item><child>interior</child><parent>shared</parent></Item><Item><child>shared</child><parent>car_tex</parent></Item></txdRelationships></Root>')
   self.assertEqual(app.txd_parents(p,'CAR'),['interior','shared'])
 def test_real_buffalo_metadata(self):
  z=Path('/mnt/data/umbuf4bb.zip')
  if not z.is_file():self.skipTest('Original Buffalo supplied separately; not distributed with patch.')
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)
   with zipfile.ZipFile(z) as f:(p/'vehicles.meta').write_bytes(f.read('umbuf4bb/data/vehicles.meta'))
   self.assertEqual(app.txd_parents(p,'umbuf4bb'),['vehicles_muscle_n_w_interior'])
 def test_exact_texture_resolution(self):
  entries=[{'name':'sign_2','index':1},{'name':'sign_1','index':2},{'name':'bad','error':'missing'},{'name':'hash_%08x'%geometry.joaat('good'),'index':3}];out={}
  game_textures.resolve({'sign_1','sign_3','bad','good','hash_%08x'%geometry.joaat('sign_2')},entries,out,lambda t:t['index'])
  self.assertEqual(out,{'sign_1':2,'good':3,'hash_%08x'%geometry.joaat('sign_2'):1});game_textures.resolve({'sign_1'},[{'name':'sign_1','index':4}],out,lambda t:t['index']);self.assertEqual(out['sign_1'],2)
 def test_shared_rpf_readonly_and_cache(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);game=p/'game';game.mkdir();(game/'GTA5.exe').write_bytes(b'');archive=game/'x64e.rpf';archive.write_bytes(b'unchanged');data=p/'workspace';data.mkdir();(data/'gta-path.txt').write_text(str(game));self.assertEqual(game_textures.find_game(data),game)
   calls=[]
   def mock(cli,*args):
    calls.append(args)
    if args[1]=='list':return json.dumps({'entries':[{'path':r'levels\gta5\vehicles.rpf\vehshare.ytd'},{'path':r'levels\gta5\vehicles.rpf\interior.ytd'}]}).encode()
    self.assertEqual(args[1],'extract');self.assertIn('--game-dir',args);Path(args[4]).write_bytes(b'RSC7data');return b'{}'
   with patch('game_textures.run_cli',side_effect=mock):
    files,errors=game_textures.shared_dictionaries(game,'cli',data,['interior']);self.assertEqual([f.name for f in files],['interior.ytd','vehshare.ytd']);self.assertFalse(errors);self.assertEqual(len(calls),3)
    game_textures.shared_dictionaries(game,'cli',data,['interior']);self.assertEqual(len(calls),3)
   self.assertEqual(archive.read_bytes(),b'unchanged')
 def test_embedded_dds_preserved(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);f=p/'car.yft';f.write_bytes(b'RSC7');cli=p/'cli';cli.touch()
   def fake(args,**kwargs):
    d=Path(args[4]);d.mkdir();(d/'car.yft.xml').write_text(XML);Image.new('RGBA',(4,4),'red').save(d/'body_sign.dds',format='DDS',pixel_format='DXT5');return type('R',(),{'returncode':0})()
   with patch('geometry.subprocess.run',side_effect=fake):m=geometry.extract(f,str(cli),p/'cache')
   t=m['embedded'][0];self.assertEqual(t['name'],'body_sign');ref=game_textures.png_ref(p/'cache'/(m['embedded_key']+'-dds')/t['file'],p,'embedded');self.assertEqual(Image.open(p/'material-preview'/(ref['preview_id']+'.png')).getpixel((0,0)),(255,0,0,255))
