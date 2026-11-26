import unittest,io,time
from unittest.mock import patch
from PIL import Image
from test_app import app,fixture
import download_sources as ds

class V019(unittest.TestCase):
 def test_cfx_images_not_downloads(self):
  for ext in ('png','jpeg','webp','mp4','pdf'):
   self.assertFalse(ds.candidate('https://forum.cfx.re/uploads/short-url/abc.'+ext))
  self.assertTrue(ds.candidate('https://forum.cfx.re/uploads/short-url/abc.ZIP'))
 def test_failure_cache_only_incompatible(self):
  url='https://forum.cfx.re/t/example/12345';app.remember_download_failure(url,ValueError('No se encontró un ZIP descargable con vehículos YFT.'))
  self.assertIn(app.download_key('https://forum.cfx.re/t/12345'),app.unavailable_downloads())
  app.remember_download_failure('https://forum.cfx.re/t/98765',ValueError('Descarga temporalmente no disponible.'))
  self.assertNotIn('cfx:98765',app.unavailable_downloads())
 def test_non_nested_message(self):
  def fail():raise ValueError('No se encontró un ZIP descargable con vehículos YFT. Último intento: La descarga no contiene un ZIP válido')
  with self.assertRaises(ValueError) as ctx:app.try_vehicle_sources([fail])
  self.assertEqual(str(ctx.exception).count('No se encontró un ZIP descargable'),1)
 @patch('app.fetch_vehicle_zip',return_value=['ok'])
 @patch('download_sources.release_html',return_value=['https://github.com/owner/repo/releases/download/v1/car.zip'])
 @patch('app.release_zips',return_value=[])
 def test_empty_api_html(self,api,html,fetch):
  self.assertEqual(app.auto_repo('owner/repo'),['ok']);self.assertIn('/releases/download/',fetch.call_args.args[0])
