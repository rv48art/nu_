import unittest, binding, secure, language5
import test_rc16
class RC18(unittest.TestCase):
 def test_binding(self):
  raw=language5.compile('print(42)'); b=binding.pack(raw,'pässword',True)
  self.assertEqual(binding.unpack(b,'pässword'),raw)
  r=test_rc16.Security().run_blob(b);self.assertEqual((r.returncode,r.stdout),(0,b'42\n'))
 def test_wrong_registry(self):
  b=secure.pack(b'HDR1'+bytes(32)+language5.compile('print(42)'),1,'pässword',True)
  self.assertNotEqual(test_rc16.Security().run_blob(b).returncode,0)
  with self.assertRaises(ValueError):binding.unpack(b,'pässword')
 def test_poly_multiblock(self):
  import random
  rng=random.Random(42); src='\n'.join('x = '+repr(''.join(rng.choices('abcdefghijklmnopqrstuvwxyz',k=3000))) for _ in range(5))+'\nprint(42)'
  b=secure.pack(language5.compile(src),1,'pässword',True);self.assertGreater(len(b),4096)
  r=test_rc16.Security().run_blob(b);self.assertEqual((r.returncode,r.stdout),(0,b'42\n'))
