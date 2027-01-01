import unittest, macros, constants, language5, test06
class RC9(unittest.TestCase):
 def spec(self,code,pool): return dict(version=1,dictionary=macros.digest(),constants=pool,code=code)
 def test_macros(self):
  for op,pool,expected in [(256,[9],81),(257,[3,4],5),(258,[1,2,3],6),(259,[4,8],6)]:
   raw=macros.assemble(self.spec([[1,i] for i in range(len(pool))]+[[chr(0xe000+op)],[11],[0]],pool))
   self.assertEqual(language5.run(constants.unpack(raw)),[expected]); r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(float(r.stdout),expected)
 def test_branch(self):
  raw=macros.assemble(self.spec([[12,3],[1,0],[256],[1,0],[256],[11],[0]],[7]));self.assertEqual(language5.run(constants.unpack(raw)),[49])
 def test_reject(self):
  for code in [[[3,4096]],[[256,1]],[[260]],[[12,3]]]:
   with self.assertRaises(ValueError): macros.assemble(self.spec(code,[]))
  s=self.spec([[0]],[]);s['dictionary']='wrong';self.assertRaises(ValueError,macros.assemble,s)
