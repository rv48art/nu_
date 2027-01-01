import unittest,directlex,constants,language5,test06
class RC14(unittest.TestCase):
 def check(self,op,args,indices,expected):
  pool=[];code=[]
  def emit(v):
   if isinstance(v,list):
    for x in v:emit(x)
    code.append([16,len(v)])
   else:pool.append(v);code.append([1,len(pool)-1])
  for v in args:emit(v)
  code.append([op])
  for i in indices:emit(i);code.append([17])
  code.extend([[11],[0]])
  raw=directlex.assemble(dict(version=6,dictionary=directlex.digest(6),constants=pool,code=code))
  self.assertAlmostEqual(language5.run(constants.unpack(raw))[0],expected)
  r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertAlmostEqual(float(r.stdout),expected)
 def test_cross(self):self.check(276,[[1,0,0],[0,1,0]],[2],1)
 def test_normalize(self):self.check(277,[[3,4,0]],[1],.8)
 def test_matmul(self):self.check(278,[[[1,2],[3,4]],[[5,6],[7,8]]],[1,1],50)
 def test_transpose(self):self.check(279,[[[1,2,3],[4,5,6]]],[2,1],6)
 def test_softmax(self):self.check(280,[[1000,1000]],[0],.5)
