import io, zipfile, unittest
from unittest.mock import patch
from test_app import app, fixture
import download_sources as ds

class V014(unittest.TestCase):
 def test_public_links(self):
  self.assertTrue(ds.candidate('https://forum.cfx.re/uploads/short-url/abcd.zip'))
  self.assertTrue(ds.candidate('https://www.mediafire.com/file/abc/car.zip/file'))
  self.assertTrue(ds.candidate('https://drive.google.com/file/d/abcDEF_123456/view'))
  self.assertFalse(ds.candidate('https://example.com/car.zip'))
  self.assertFalse(ds.candidate('https://store.tebex.io/package/1'))
  self.assertFalse(ds.allowed('https://download1.mediafire.com.evil.example/car.zip'))
  self.assertFalse(ds.allowed('https://127.0.0.1/car.zip'))
  self.assertFalse(ds.allowed('https://github.com:8443/a/b'))
  self.assertEqual(ds.resolve('https://github.com/owner/repo/blob/main/pack.zip'),['https://raw.githubusercontent.com/owner/repo/main/pack.zip'])
 def test_drive(self):
  self.assertEqual(ds.resolve('https://drive.google.com/file/d/abcDEF_123456/view'),['https://drive.google.com/uc?export=download&id=abcDEF_123456'])
  self.assertFalse(ds.candidate('https://drive.google.com/drive/folders/abcDEF_123456'))
 @patch('download_sources.page')
 def test_mediafire(self,page):
  p=ds.Anchors();p.feed('<a href="https://evil.example/car.zip">advert</a><a id="downloadButton" href="https://download123.mediafire.com/key/car.zip">Download</a>');page.return_value=p
  self.assertEqual(ds.resolve('https://www.mediafire.com/file/abc/car.zip/file'),['https://download123.mediafire.com/key/car.zip'])
 @patch('download_sources.page')
 def test_release_html(self,page):
  p=ds.Anchors();p.feed('<include-fragment src="/owner/repo/releases/expanded_assets/v1"></include-fragment>');q=ds.Anchors();q.feed('<a href="/owner/repo/releases/download/v1/car.zip">zip</a><a href="/other/repo/releases/download/v1/car.zip">other</a>');page.side_effect=[p,q]
  self.assertEqual(ds.release_html('owner/repo'),['https://github.com/owner/repo/releases/download/v1/car.zip'])
 @patch('app.fetch_vehicle_zip',return_value=['ok'])
 @patch('download_sources.release_html',return_value=['https://github.com/owner/repo/releases/download/v1/car.zip'])
 @patch('app.release_zips',side_effect=OSError('403'))
 def test_api_fallback(self,api,html,fetch):
  self.assertEqual(app.auto_repo('owner/repo'),['ok']);self.assertIn('/releases/download/',fetch.call_args.args[0])
 def test_nested(self):
  outer=io.BytesIO()
  with zipfile.ZipFile(outer,'w') as z:z.writestr('pack/car.zip',fixture().getvalue())
  inner,owned=app.vehicle_archive(outer)
  try:
   self.assertTrue(owned);self.assertEqual(app.import_zip(inner,'car.zip')[0]['models'],['haven_test'])
  finally:inner.close()
 def test_nested_traversal(self):
  outer=io.BytesIO()
  with zipfile.ZipFile(outer,'w') as z:z.writestr('../car.zip',fixture().getvalue())
  with self.assertRaises(ValueError):app.vehicle_archive(outer)
 @patch('app.fetch_vehicle_zip',return_value=['ok'])
 @patch('app.topic_info',return_value={'links':['https://drive.google.com/file/d/abcDEF_123456/view']})
 def test_cfx_drive(self,topic,fetch):
  self.assertEqual(app.auto_cfx('https://forum.cfx.re/t/123'),['ok']);self.assertIn('export=download',fetch.call_args.args[0])
 @patch('app.fetch_vehicle_zip')
 @patch('app.topic_info',return_value={'links':['https://forum.cfx.re/uploads/car.zip'],'paid':True})
 def test_paid_block(self,topic,fetch):
  with self.assertRaisesRegex(ValueError,'pago'):app.auto_cfx('https://forum.cfx.re/t/123')
  fetch.assert_not_called()
