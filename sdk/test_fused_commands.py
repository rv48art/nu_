import unittest,compound_commands as c,directlex,constants,language5,test06
class Fused(unittest.TestCase):
 def spec(self,code,pool,v):
  return dict(version=v,dictionary=directlex.digest(v),compound_version=2 if v==7 else 1,compound_dictionary=c.fused_digest() if v==7 else c.digest(),constants=pool,code=code)
 def compare(self,code,pool):
  a=c.assemble(self.spec(code,pool,6));b=c.assemble_fused(self.spec(code,pool,7))
  self.assertEqual(language5.run(constants.unpack(a)),language5.run(constants.unpack(b)))
  for raw in (a,b):
   r=test06.Native().run_raw(raw);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(list(map(float,r.stdout.splitlines())),language5.run(constants.unpack(a)))
  self.assertEqual(len(a)-len(b),1)
 def test_all(self):
  for name,pool in zip(c.COMPOUNDS,([4],[-3],[1,-2,3],[1,2,3,4,5,6],[-1,3])):
   with self.subTest(name=name): self.compare([[1,i] for i in range(len(pool))]+([[16,len(pool)]] if name.startswith('ring') else [])+[[name],[11],[0]],pool)
 def test_branch(self): self.compare([[12,2],['arc:relu-square'],[1,0],[11],[0]],[4])
 def test_bad_dictionary(self):
  with self.assertRaises(ValueError): c.assemble_fused(dict(self.spec([[0]],[],7),compound_dictionary='bad'))
 def test_overflow(self):
  for v,fn in [(6,c.assemble),(7,c.assemble_fused)]:
   raw=fn(self.spec([[1,0],['arc:square-sqrt'],[0]],[2**62],v))
   with self.assertRaises(ValueError): language5.run(constants.unpack(raw))
   self.assertNotEqual(test06.Native().run_raw(raw).returncode,0)
