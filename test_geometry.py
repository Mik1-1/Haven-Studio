import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import geometry
from test_app import app,fixture
XML='''<Fragment><Drawable><ShaderGroup><Shaders><Item><Name>vehicle_paint</Name><Parameters><Item name="DiffuseSampler" type="Texture"><Name>body_sign</Name></Item></Parameters></Item></Shaders></ShaderGroup><DrawableModelsHigh><Item><Geometries><Item><ShaderIndex value="0"/><VertexBuffer><Layout><Position/><Normal/><TexCoord0/><TexCoord1/></Layout><Data>
0 0 0   0 0 1   0 0   0.1 0.2
1 0 0   0 0 1   1 0   0.8 0.2
0 1 0   0 0 1   0 1   0.1 0.8
</Data></VertexBuffer><IndexBuffer><Data>0 1 2</Data></IndexBuffer></Item></Geometries></Item></DrawableModelsHigh></Drawable></Fragment>'''
class TestGeometry(unittest.TestCase):
 def test_xml_uv_and_thumbnail(self):
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/'fixture.yft.xml';f.write_text(XML);mesh=geometry.mesh_xml(f)
   self.assertEqual(mesh['groups'][0]['uvs']['TexCoord1'][0],[.1,.2]);self.assertEqual(mesh['groups'][0]['textures'][0]['texture'],'body_sign');self.assertEqual(geometry.thumbnail(mesh).size,(320,180))
 def test_vehicle_card(self):
  p=app.import_zip(fixture(),'test.zip')[0];self.assertEqual(p['vehicles'][0]['model'],'haven_test');self.assertEqual(len(p['vehicles'][0]['textures']),1)
 @patch('app.fetch_vehicle_zip',return_value=[])
 @patch('app.topic_info',return_value={'links':['https://github.com/example/repo/releases/download/v1/car.zip']})
 def test_cfx_external_github(self,info,fetch):
  app.auto_cfx('https://forum.cfx.re/t/123');fetch.assert_called_once_with('https://github.com/example/repo/releases/download/v1/car.zip','car.zip')
 @patch('app.release_zips',side_effect=Exception('403'))
 @patch('app.fetch_vehicle_zip',return_value=[])
 def test_github_api_fallback(self,fetch,releases):
  app.auto_repo('example/repo');fetch.assert_called_once_with('https://github.com/example/repo/archive/HEAD.zip','repo.zip')
 def test_untrusted_host(self):
  self.assertFalse(app.direct_zip('https://github.com.example.org/car.zip'))
if __name__=='__main__':unittest.main()
