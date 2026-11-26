import io,zipfile,tempfile,unittest
from pathlib import Path
import engine_setup as e
class EngineSetupTests(unittest.TestCase):
 def archive(self,names):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for n in names:z.writestr('repo/tools/CodeWalkerCLI/'+n,b'fixture')
  return b.getvalue()
 def test_expected_files(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);e.unpack(self.archive(list(e.REQUIRED)+['extra.exe','build.ps1']),p);self.assertEqual({x.name for x in p.iterdir()},e.REQUIRED)
 def test_incomplete(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):e.unpack(self.archive(['codewalker-cli.exe']),Path(d))
 def test_duplicate(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):e.unpack(self.archive(['codewalker-cli.exe','CODEWALKER-CLI.EXE']),Path(d))
