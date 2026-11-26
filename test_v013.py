import tempfile, struct, unittest
from pathlib import Path
from PIL import Image
from unittest.mock import patch
import textures, game_textures

class V013(unittest.TestCase):
 def test_a8_with_pitch(self):
  header=bytearray(128);header[:4]=b'DDS '
  struct.pack_into('<7I',header,4,124,0x100f,2,3,4,0,1)
  struct.pack_into('<8I',header,76,32,2,0,8,0,0,0,255)
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'alpha.dds';p.write_bytes(header+bytes([0,127,255,0,10,20,30,0]));im=textures.decode_dds(p)
   self.assertEqual(list(im.getchannel('A').getdata()),[0,127,255,10,20,30]);self.assertEqual(im.getpixel((1,0)),(255,255,255,127))
   ref=game_textures.png_ref(p,Path(td),'test');self.assertTrue((Path(td)/'material-preview'/(ref['preview_id']+'.png')).is_file())
 def test_bad_texture_does_not_stop_dictionary(self):
  errors=[];out={}
  def decode(t):
   if t['name']=='a':raise NotImplementedError('Unknown pixel format flags 2')
   return t['index']
  game_textures.resolve({'a','b'},[{'name':'a','index':0},{'name':'b','index':1}],out,decode,errors)
  self.assertEqual(out,{'b':1});self.assertIn('flags 2',errors[0])
 def test_parent_in_unlisted_dlc(self):
  with tempfile.TemporaryDirectory() as td:
   game=Path(td)/'game';game.mkdir();base=game/'x64e.rpf';base.touch();dlc=game/'update/x64/dlcpacks/mpother/dlc.rpf';dlc.parent.mkdir(parents=True);dlc.touch();calls=[]
   def archive(game,cli,data,a,names):
    calls.append((a,names));return ([a.parent/'interior.ytd'] if a==dlc else []),[]
   with patch('game_textures.archive_dictionaries',side_effect=archive):files,errors=game_textures.shared_dictionaries(game,'cli',Path(td),['interior'])
   self.assertEqual([p.name for p in files],['interior.ytd']);self.assertEqual(calls[-1][1],['interior.ytd']);self.assertFalse(errors)
