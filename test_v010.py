import unittest
from unittest.mock import patch
from test_app import app
import geometry
class V010(unittest.TestCase):
 def test_exclude_photo_taker(self):
  self.assertFalse(app.vehicle_candidate('FREE FiveM Vehicle Photo Taker | Studio Photos for Add-on Cars | Exports to All Garages | Qbox / QBCore / ESX','car free'))
  self.assertTrue(app.vehicle_candidate('[FREE] Unmarked Buffalo 4 Police Vehicle','car free'))
 @patch('app.public_json',return_value={'topics':[{'id':1,'title':'FREE FiveM Vehicle Photo Taker','tags':['car','free']},{'id':2,'title':'[FREE] Police Buffalo','tags':['car','free']}]})
 def test_search_excludes_tools(self,api):
  urls={x['url'] for x in app.search('', 'Cfx.re','free')['items']};self.assertNotIn('https://forum.cfx.re/t/1',urls);self.assertIn('https://forum.cfx.re/t/2',urls)
 @patch('app.fetch_vehicle_zip',side_effect=[ValueError('La descarga no incluye vehículos YFT extraídos.'),['good']])
 @patch('app.topic_info',return_value={'links':['https://forum.cfx.re/uploads/docs.zip','https://forum.cfx.re/uploads/car.zip']})
 def test_next_archive(self,info,fetch):
  self.assertEqual(app.auto_cfx('https://forum.cfx.re/t/123'),['good']);self.assertEqual(fetch.call_count,2)
 @patch('app.fetch_vehicle_zip',side_effect=ValueError('Defender detectó amenaza'))
 @patch('app.topic_info',return_value={'links':['https://forum.cfx.re/uploads/a.zip','https://forum.cfx.re/uploads/b.zip']})
 def test_no_security_bypass(self,info,fetch):
  with self.assertRaisesRegex(ValueError,'Defender'):app.auto_cfx('https://forum.cfx.re/t/123')
  self.assertEqual(fetch.call_count,1)
 def test_texture_match(self):
  self.assertTrue(geometry.texture_match('BUFFALO_sign_1.dds','buffalo_sign_2'))
  self.assertTrue(geometry.texture_match('hash_%08x'%geometry.joaat('body_sign_1'),'body_sign_1'))
  self.assertFalse(geometry.texture_match('buffalo_sign_1','other_sign_1'))
