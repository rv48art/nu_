import unittest,tempfile,os
from pathlib import Path
from vault import transform,CHUNK
class Vault(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); key=os.urandom(32)
   for i,n in enumerate([0,1,CHUNK,CHUNK+13,65*CHUNK]):
    a,b,c=[p/f'{x}{i}' for x in 'abc']; a.write_bytes(os.urandom(n)); transform(a,b,key); transform(b,c,key,True); self.assertEqual(a.read_bytes(),c.read_bytes())
 def test_reject(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a,b,c=p/'a',p/'b',p/'c'; key=os.urandom(32); a.write_bytes(b'x'*(CHUNK+1)); transform(a,b,key); raw=b.read_bytes()
   for bad in [raw[:-1],raw+b'x',raw[:40]+bytes([raw[40]^1])+raw[41:],raw[:4]+bytes([raw[4]^1])+raw[5:]]:
    b.write_bytes(bad)
    with self.assertRaises(Exception): transform(b,c,key,True)
    self.assertFalse(c.exists())
   b.write_bytes(raw)
   with self.assertRaises(Exception): transform(b,c,os.urandom(32),True)
   self.assertFalse(c.exists()); c.write_bytes(b'keep')
   with self.assertRaises(FileExistsError): transform(b,c,key,True)
   self.assertEqual(c.read_bytes(),b'keep')
   self.assertFalse(list(p.glob('.haruvault-*')))
