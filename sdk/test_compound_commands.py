import unittest,compound_commands as c,directlex,constants,language5
class CompoundTests(unittest.TestCase):
 def spec(self,code): return dict(version=6,dictionary=directlex.digest(6),compound_version=1,compound_dictionary=c.digest(),constants=[-3,4],code=code)
 def test_all_expansions(self):
  for name,ops in c.COMPOUNDS.items():
   s=self.spec([[name],[0]])
   self.assertEqual(c.assemble(s),directlex.assemble(dict(s,code=[[o] for o in ops]+[[0]])))
 def test_execution(self):
  for i,expected in [(0,0),(1,16)]:
   self.assertEqual(language5.run(constants.unpack(c.assemble(self.spec([[1,i],['arc:relu-square'],[11],[0]]))))[0],expected)
 def test_branch(self):
  s=self.spec([[12,2],['arc:relu-square'],[1,1],[11],[0]])
  self.assertEqual(language5.run(constants.unpack(c.assemble(s)))[0],4)
 def test_invalid(self):
  for s in [dict(self.spec([[0]]),compound_dictionary='bad'),self.spec([['arc:relu-square',1]]),self.spec([[12,2],[0]])]:
   with self.assertRaises(ValueError): c.assemble(s)
