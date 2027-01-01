import unittest, geometry as g, secure, math
class Geometry(unittest.TestCase):
 def setUp(self): self.v=[(0.,0.,0.),(1.,0.,0.),(.12345,1.,0.)]; self.f=[(0,1,2)]
 def test_exact(self): self.assertEqual(g.decode(g.encode(self.v,self.f)),(self.v,self.f))
 def test_quant(self):
  for b in (8,16,24):
   v,f=g.decode(g.encode(self.v,self.f,b)); self.assertEqual(f,self.f); self.assertLessEqual(max(abs(x-y) for a,c in zip(v,self.v) for x,y in zip(a,c)),.5/((1<<b)-1)+1e-12)
 def test_bad(self):
  with self.assertRaises(ValueError): g.encode(self.v,[(0,1,3)])
  with self.assertRaises(ValueError): g.decode(g.encode(self.v,self.f)[:-1])
 def test_secure(self):
  raw=g.encode(self.v,self.f,16); blob=secure.pack(raw,password='test password',poly=True); self.assertEqual(secure.unpack(blob,'test password',True)[1],raw)
if __name__=='__main__': unittest.main()
