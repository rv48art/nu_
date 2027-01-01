import unittest,api,secure,language5,base64,os,random
class API(unittest.TestCase):
 def test_roundtrip(self):
  b=os.urandom(8192); x=api.dispatch({'op':'encode','data':api.b64(b)}); self.assertEqual(api.binary(api.dispatch({'op':'decode',**x})['data']),b)
 def test_compile(self):
  x=api.dispatch({'op':'compile','source':'print(2+3)'}); k,b=secure.unpack(api.binary(x['data'])); self.assertEqual(k,1); self.assertEqual(list(language5.run(b)),[5])
 def test_reject_run(self):
  with self.assertRaises(ValueError): api.dispatch({'op':'run','data':''})
 def test_reject_extra(self):
  with self.assertRaises(ValueError): api.dispatch({'op':'info','path':'/etc/passwd'})
 def test_reject_large_declared(self):
  with self.assertRaises(ValueError): api.dispatch({'op':'decode','data':api.b64(b'HDD3\x00\x01'+(api.MAX_DATA+1).to_bytes(4,'little'))})
 def test_malformed(self):
  r=random.Random(48)
  for i in range(300):
   b=r.randbytes(r.randrange(0,100))
   with self.assertRaises(ValueError): api.dispatch({'op':'decode','data':api.b64(b)})
