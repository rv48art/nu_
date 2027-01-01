import unittest, tempfile, pathlib, subprocess
import secure, language5, constants
class Security(unittest.TestCase):
 def run_blob(self,b,p='pässword',mode=True):
  with tempfile.TemporaryDirectory() as d:
   f=pathlib.Path(d)/'program';f.write_bytes(b)
   return subprocess.run(['./native']+(['--secure'] if mode else [])+[str(f)],input=p.encode(),capture_output=True,timeout=10)
 def test_valid(self):
  for raw in [language5.compile('print(42)'),constants.pack(language5.compile('print(42)'))]:
   r=self.run_blob(secure.pack(raw,1,'pässword'));self.assertEqual((r.returncode,r.stdout),(0,b'42\n'),r.stderr)
 def test_rejection(self):
  b=secure.pack(language5.compile('print(42)'),1,'pässword')
  for i in [4,5,6,10,26,38,len(b)-1]:
   c=bytearray(b);c[i]^=1;r=self.run_blob(c);self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,b'')
  for c in [b[:-1],b+b'x',secure.pack(language5.compile('print(42)'),1),language5.compile('print(42)')]:
   r=self.run_blob(c);self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,b'')
  for p in ['wrong','', 'x'*1025]:self.assertNotEqual(self.run_blob(b,p).returncode,0)
  self.assertNotEqual(self.run_blob(b,mode=False).returncode,0)
 def test_poly_supported(self):
  self.assertEqual(self.run_blob(secure.pack(language5.compile('print(42)'),1,'pässword',True)).stdout,b'42\n')
