import unittest, tempfile, pathlib, subprocess
import executable_parameters as e, directlex, constants
class NativeNP1(unittest.TestCase):
 def check(self,rows,expected):
  raw=directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=rows)); b=e.encode(raw); self.assertTrue(b.startswith(b'NP1'))
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'p';p.write_bytes(b); r=subprocess.run(['./native',str(p)],capture_output=True,timeout=5);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout.decode().splitlines(),expected)
   for bad in (b[:-1],b+b'\0',b'NP1\xff'):
    p.write_bytes(bad);self.assertNotEqual(subprocess.run(['./native',str(p)],capture_output=True,timeout=5).returncode,0)
 def test_defaults(self): self.check([[1,0],[11]]*100+[[0]],['4']*100)
 def test_branch(self): self.check([[12,201]]+[[1,0],[19]]*100+[[1,0],[11],[0]],['4'])
 def test_fused(self): self.check([[1,0],[281],[11]]*100+[[0]],['16']*100)
