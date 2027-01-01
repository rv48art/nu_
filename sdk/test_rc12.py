import unittest,directlex,constants,language5,test06
class RC12(unittest.TestCase):
 def check(self,op,pool,expected,array=False):
  code=[[1,i] for i in range(len(pool))]+([[16,len(pool)]] if array else [])+[[op],[11],[0]]
  raw=directlex.assemble(dict(version=4,dictionary=directlex.digest(4),constants=pool,code=code))
  self.assertEqual(language5.run(constants.unpack(raw)),[expected]);r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(float(r.stdout),expected)
 def test_text(self):
  self.check(265,['你好','你好'],1);self.check(265,['é','e'],0)
 def test_sum(self): self.check(266,[1,2.5,-1],2.5,True);self.check(266,[],0,True)
 def test_dot(self): self.check(267,[1,2,3,4],11)
 def test_distance(self): self.check(268,[0,0,0,2,3,6],7)
