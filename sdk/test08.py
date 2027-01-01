import unittest,media,secure,os
class Media(unittest.TestCase):
 def test_roundtrip(self):
  for data in (b'',bytes(range(256))*100,os.urandom(4096),b'RIFF'+b'\0'*1000):self.assertEqual(media.decode(media.encode(data)),data)
 def test_secure(self):
  data=b'example'*100; b=media.encode(data,'password',True); self.assertEqual(media.decode(b,'password',True),data)
  with self.assertRaises(Exception):media.decode(b,'wrong',True)
 def test_invalid(self):
  with self.assertRaises(ValueError):media.decode(secure.pack(b'HDM1\2abc'))
  with self.assertRaises(ValueError):media.decode(secure.pack(b'not media'))
 def test_downgrade(self):
  with self.assertRaises(ValueError):media.decode(media.encode(b'abc'),require_secure=True)
