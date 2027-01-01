import unittest,tempfile,pathlib,os
from core import transform,CHUNK
class Streaming(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   a,b,c=[pathlib.Path(d)/x for x in 'abc']; a.write_bytes(os.urandom(CHUNK+17)+b'x'*CHUNK)
   transform(a,b,'password',poly=True); transform(b,c,'password',True); self.assertEqual(a.read_bytes(),c.read_bytes())
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as d:
   a,b,c=[pathlib.Path(d)/x for x in 'abc']; a.write_bytes(b'hello'); transform(a,b,'password'); b.write_bytes(b.read_bytes()[:-1]);
   with self.assertRaises(Exception): transform(b,c,'password',True)
   self.assertFalse(c.exists())
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:
   a,b,c=[pathlib.Path(d)/x for x in 'abc']; a.touch(); transform(a,b); transform(b,c,decode=True); self.assertEqual(c.read_bytes(),b'')
 def test_downgrade(self):
  with tempfile.TemporaryDirectory() as d:
   a,b,c=[pathlib.Path(d)/x for x in 'abc']; a.touch(); transform(a,b)
   with self.assertRaises(ValueError): transform(b,c,'password',True)
 def test_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=[pathlib.Path(d)/x for x in 'ab']; a.touch(); b.write_bytes(b'keep')
   with self.assertRaises(FileExistsError): transform(a,b)
   self.assertEqual(b.read_bytes(),b'keep')
