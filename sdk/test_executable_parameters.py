import unittest, executable_parameters as e, directlex, constants, language5
class TestExecutableParameters(unittest.TestCase):
 def make(self,rows): return directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=rows))
 def test_roundtrip(self):
  b=self.make([[1,0],[19]]*100+[[0]])
  c=e.encode(b); self.assertTrue(c.startswith(b'NP1')); self.assertLess(len(c),len(b)); self.assertEqual(e.decode(c),constants.unpack(b)); self.assertEqual(e.run(c),language5.run(constants.unpack(b)))
 def test_fused(self):
  b=self.make([[1,0],[281],[11]]*100+[[0]])
  self.assertEqual(e.run(e.encode(b)),language5.run(constants.unpack(b)))
 def test_branch(self):
  b=self.make([[12,201]]+[[1,0],[19]]*100+[[1,0],[11],[0]])
  self.assertEqual(e.run(e.encode(b)),[4])
 def test_small(self):
  b=self.make([[0]]); self.assertEqual(e.encode(b),b)
 def test_corruption(self):
  b=e.encode(self.make([[1,0],[19]]*100+[[0]]))
  for bad in (b[:-1],b+b'\0',b'NP1\xff'):
   with self.assertRaises(ValueError): e.decode(bad)
