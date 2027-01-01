import unittest,tempfile,pathlib,subprocess
import executable_parameters as e,directlex,operand_extended as op
from compact import readvar
class Canonical(unittest.TestCase):
 def test_nonminimal_defaults(self):
  raw=directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=[[1,0],[11]]*100+[[0]]))
  b=e.encode(raw); self.assertTrue(b.startswith(b'NP1')); self.assertEqual(b[-1],2)
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'p'
   for block in (b'\0'+op.encode([0]*100),b'\1'+bytes(13),b'\1'+b'\1'+bytes(12)+op.encode([0])):
    p.write_bytes(b[:-1]+block)
    self.assertNotEqual(subprocess.run(['./native',str(p)],capture_output=True,timeout=5).returncode,0)
