import unittest
import schema_executable as s, executable_parameters as e, constants, directlex
from shared_parameters import Registry
class SchemaExecutableTests(unittest.TestCase):
 def setUp(self):
  self.args=[v for i in range(200) for v in (0,i)]; self.r=Registry([(1,1,self.args)])
  self.b=directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=[[1,0] if j==0 else [3,i] for i in range(200) for j in range(2)]+[[0]]))
 def test_roundtrip(self):
  c=s.encode(self.b,self.r,[(1,1)])
  self.assertTrue(c.startswith(b'NP2')); self.assertLess(len(c),len(e.encode(self.b)))
  self.assertEqual(s.decode(c,self.r),constants.unpack(self.b)); self.assertEqual(s.run(c,self.r),e.run(self.b))
  print('sizes',len(self.b),len(e.encode(self.b)),len(c))
 def test_wrong_schema(self):
  c=s.encode(self.b,self.r,[(1,1)])
  for r in (Registry([]),Registry([(1,1,[0]*400)])):
   with self.assertRaises(ValueError): s.decode(c,r)
 def test_truncation(self):
  c=s.encode(self.b,self.r,[(1,1)])
  for bad in (c[:-1],c+b'\0',b'NP2\xff'):
   with self.assertRaises(ValueError): s.decode(bad,self.r)
 def test_fallback(self):
  self.assertEqual(s.encode(self.b,self.r),e.encode(self.b))
  self.assertEqual(s.decode(e.encode(self.b),self.r),constants.unpack(self.b))
