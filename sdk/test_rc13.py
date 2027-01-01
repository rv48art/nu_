import unittest,directlex,constants,language5,test06
class RC13(unittest.TestCase):
 def check(self,op,pool,expected,array=False):
  code=[[1,i] for i in range(len(pool))]+([[16,len(pool)]] if array else [])+[[op],[11],[0]]
  raw=directlex.assemble(dict(version=5,dictionary=directlex.digest(5),constants=pool,code=code))
  self.assertAlmostEqual(language5.run(constants.unpack(raw))[0],expected);r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertAlmostEqual(float(r.stdout),expected)
 def test_mean(self): self.check(269,[1,2,3],2,True)
 def test_min(self): self.check(270,[1,-2,3],-2,True)
 def test_max(self): self.check(271,[1,-2,3],3,True)
 def test_variance(self): self.check(272,[1,3],1,True)
 def test_dot(self): self.check(273,[1,2,3,4,5,6],32)
 def test_relu(self): self.check(274,[-2],0);self.check(274,[2],2)
 def test_sigmoid(self): self.check(275,[0],.5);self.check(275,[-1000],0);self.check(275,[1000],1)
 def test_empty(self):
  raw=directlex.assemble(dict(version=5,dictionary=directlex.digest(5),constants=[],code=[[16,0],[269],[11],[0]]))
  with self.assertRaises(ValueError): language5.run(constants.unpack(raw))
  self.assertNotEqual(test06.Native().run_raw(raw).returncode,0)
