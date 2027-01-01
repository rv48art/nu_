import unittest, tempfile, pathlib, subprocess
import program_optimizer as p, language5 as vm, directlex, schema_executable as se
from shared_parameters import Registry
class Optimizer(unittest.TestCase):
 def raw(self,code,pool=[4]):
  return directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=pool,code=code))
 def check(self,code,pool=[4]):
  r=Registry([]); a=self.raw(code,pool); b=p.optimize(a,r)
  self.assertLessEqual(len(b),len(a)); self.assertEqual(vm.run(se.decode(a,r)),vm.run(se.decode(b,r)))
  with tempfile.TemporaryDirectory() as d:
   f=pathlib.Path(d)/'p'; f.write_bytes(b); x=subprocess.run(['./native',str(f)],capture_output=True,timeout=5); self.assertEqual(x.returncode,0,x.stderr)
   f.write_bytes(a); y=subprocess.run(['./native',str(f)],capture_output=True,timeout=5); self.assertEqual(x.stdout,y.stdout)
  return a,b
 def test_fusion(self):
  a,b=self.check([[1,0],[274],[256],[11],[0]]); self.assertLess(len(b),len(a))
 def test_target_second(self):
  a,b=self.check([[1,0],[12,3],[274],[256],[11],[0]]); self.assertEqual(p.fuse(se.decode(a,Registry([]))),se.decode(a,Registry([])))
 def test_relocation(self): self.check([[1,0],[274],[256],[12,5],[0],[11],[0]])
 def test_no_growth(self): self.check([[0]])
 def test_invalid_target(self):
  with self.assertRaises(ValueError): p.fuse(b'VM5\0\x0c\x09')
 def test_idempotent(self):
  r=Registry([]); a=self.raw([[1,0],[274],[256],[11],[0]]); b=p.optimize(a,r); self.assertEqual(p.optimize(b,r),b)
