import unittest,os,compact,secure,haru
from legacy import compile_source
from cryptography.exceptions import InvalidTag
class Tests(unittest.TestCase):
 def test_execution(self):
  src=__import__('pathlib').Path('demo.py').read_text(); self.assertEqual(compact.run(compact.compile(src)),[45]); self.assertEqual(compact.decode(compact.compile(src)),compile_source(src))
 def test_negative(self): self.assertEqual(compact.run(compact.compile('print(0-123456)')) ,[-123456])
 def test_archive(self):
  for d in (b'',os.urandom(9000),b'abc'*10000): self.assertEqual(secure.unpack(secure.pack(d)),(0,d))
 def test_poly(self):
  d=os.urandom(9000); b=secure.pack(d,password='test password',poly=True); self.assertEqual(secure.unpack(b,'test password',True),(0,d)); self.assertNotEqual(b,secure.pack(d,password='test password',poly=True))
  with self.assertRaises(InvalidTag): secure.unpack(b,'wrong')
  with self.assertRaises(InvalidTag): secure.unpack(b[:-1]+bytes([b[-1]^1]),'test password')
 def test_downgrade(self):
  with self.assertRaises(ValueError): secure.unpack(secure.pack(b'abc'),require_secure=True)
 def test_bad(self):
  for d in (b'\x00',b'\xf1',b'\xf1\x00',b'\x1b'):
   with self.assertRaises(ValueError): compact.decode(d)
 def test_loop(self):
  with self.assertRaises(ValueError): compact.run(compact.compile('while 1:\n x=1'),100)
 def test_old(self): self.assertEqual(haru.run(haru.unpack(haru.pack(compile_source('print(42)'),1))[1]),[42])
if __name__=='__main__': unittest.main()
