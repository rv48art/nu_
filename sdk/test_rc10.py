import unittest,directlex,macros,constants,language5,test06
class RC10(unittest.TestCase):
 def spec(self,op,pool): return dict(version=2,dictionary=directlex.digest(),constants=pool,code=[[1,i] for i in range(len(pool))]+[[op],[11],[0]])
 def test_direct(self):
  for op,pool,expected in [(256,[9],81),(257,[3,4],5),(258,[1,2,3],6),(259,[4,8],6)]:
   s=self.spec(op,pool);raw=directlex.assemble(s);self.assertEqual(language5.run(constants.unpack(raw)),[expected]);r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(float(r.stdout),expected)
 def test_reject(self):
  s=self.spec(256,['x']);raw=directlex.assemble(s);self.assertRaises(ValueError,language5.run,constants.unpack(raw));self.assertNotEqual(test06.Native().run_raw(raw).returncode,0)
 def test_size(self):
  s=self.spec(257,[3,4]);a=directlex.assemble(s);s.update(version=1,dictionary=macros.digest());self.assertLess(len(a),len(macros.assemble(s)))
