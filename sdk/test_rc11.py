import unittest,directlex,constants,language5,test06
class RC11(unittest.TestCase):
 def build(self,op,pool,version=3):
  return directlex.assemble(dict(version=version,dictionary=directlex.digest(version),constants=pool,code=[[1,i] for i in range(len(pool))]+[[op],[11],[0]]))
 def test_commands(self):
  for op,pool,expected in [(260,[-9],9),(261,[2,3],2),(262,[2,3],3),(263,[9,0,5],5),(264,[0,0,3,4],5)]:
   with self.subTest(op=op):
    raw=self.build(op,pool);self.assertEqual(language5.run(constants.unpack(raw)),[expected]);r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(float(r.stdout),expected)
 def test_bad_bounds(self):
  raw=self.build(263,[1,5,0]);self.assertRaises(ValueError,language5.run,constants.unpack(raw));self.assertNotEqual(test06.Native().run_raw(raw).returncode,0)
 def test_old_registry(self):
  self.assertEqual(directlex.digest(),'6bd4e393efb7810e1023c8b5aa1942dd9b906477d87d125e61cca2d42a096931');self.assertRaises(ValueError,self.build,260,[1],2)
