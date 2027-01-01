import unittest,json,pathlib,dictionary,language5,test06,constants
class RC17(unittest.TestCase):
 def load(self,name):
  d=json.loads((pathlib.Path(__file__).parent/'dictionaries'/ (name+'.json')).read_text());return d['dictionary'],d['sha256']
 def test_all(self):
  for n in ('math','geometry','ai','python','javascript'):dictionary.validate(*self.load(n))
 def test_native(self):
  d,h=self.load('math');raw=dictionary.assemble({'constants':[7],'code':[[1,0],['square'],[11],[0]]},d,h);self.assertEqual(language5.run(constants.unpack(raw))[0],49);r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(float(r.stdout),49)
 def test_tamper(self):
  d,h=self.load('math');d['aliases']['square']=257
  with self.assertRaises(ValueError):dictionary.validate(d,h)
 def test_unknown(self):
  d,h=self.load('math');d['aliases']['shell']=255
  with self.assertRaises(ValueError):dictionary.validate(d,dictionary.digest(d))
