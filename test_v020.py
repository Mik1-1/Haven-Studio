import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from test_app import app

class V020(unittest.TestCase):
 def test_detect_server_and_cfg_directory(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);root=base/'FXServer'/'txData'/'QboxServer';(root/'resources').mkdir(parents=True);cfg=root/'server.cfg';cfg.write_text('# test')
   self.assertEqual(app.cfg_paths(str(root))[0],cfg)
   self.assertEqual(app.discover_servers([base]),[{'cfg':str(cfg),'label':'QboxServer'}])
   (base/'unrelated').mkdir();self.assertRaises(ValueError,app.cfg_paths,str(base/'unrelated'))
 @patch('app.public_json')
 def test_brand_search_and_duplicates(self,api):
  def response(url):
   if 'api.github' in url:return {'items':[]}
   return {'topics':[{'id':1,'title':'Porsche 911','tags':['car','free']},{'id':2,'title':'Vehicle Photo Taker','tags':['script','free']}]}
  api.side_effect=response
  result=app.search('porsche','all','free')
  self.assertEqual([x['name'] for x in result['items']],['Porsche 911'])
  self.assertTrue(any('porsche+fivem' in call.args[0] for call in api.call_args_list))
 @patch('app.public_json',side_effect=OSError('temporary'))
 def test_source_failure_keeps_local(self,api):
  result=app.search('buffalo','all','free');self.assertTrue(result['notice']);self.assertTrue(any('Buffalo' in x['name'] for x in result['items']))
