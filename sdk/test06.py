import unittest, subprocess, tempfile, pathlib
import language5
class Native(unittest.TestCase):
 def run_raw(self,b):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'raw';p.write_bytes(b)
   return subprocess.run(['./native',str(p)],capture_output=True,text=True,timeout=5)
 def test_numeric(self):
  for s in ['x=0\ns=0\nwhile x<10:\n s=s+x\n x=x+1\nprint(s)','print(sqrt(81))\nprint(3/4)','print(-7//3)\nprint(-7%3)']:
   b=language5.compile(s);r=self.run_raw(b);self.assertEqual(r.returncode,0);self.assertEqual(list(map(float,r.stdout.splitlines())),language5.run(b))
 def test_invalid(self): self.assertNotEqual(self.run_raw(b'VM5\0\xff').returncode,0)
 def test_unsupported(self): self.assertNotEqual(self.run_raw(b"VM5\0\xff").returncode,0)
 def test_limit(self): self.assertNotEqual(self.run_raw(language5.compile('while 1:\n x=1')).returncode,0)
