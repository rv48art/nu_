import unittest,tempfile,pathlib,subprocess
import schema_executable as s, operand_extended as o,directlex
from shared_parameters import Registry
class NativeNP2(unittest.TestCase):
 def test_execution(self):
  args=[v for i in range(200) for v in (0,i)]
  r=Registry([(1,1,args)])
  raw=directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=[[1,0] if j==0 else [3,i] for i in range(200) for j in range(2)]+[[1,0],[11],[0]]))
  args.append(0);r=Registry([(1,1,args)])
  c=s.encode(raw,r,[(1,1)]);self.assertTrue(c.startswith(b'NP2'))
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'p';q=pathlib.Path(d)/'schema';q.write_bytes(o.encode(args));p.write_bytes(c)
   def run():return subprocess.run(['./native','--schema',str(q),str(p)],capture_output=True,timeout=5)
   self.assertEqual(run().stdout,b'4\n');self.assertEqual(run().returncode,0)
   for bad in (c[:-1],c+b'\0',c[:5]+bytes([c[5]^1])+c[6:]):
    p.write_bytes(bad);self.assertNotEqual(run().returncode,0)
   p.write_bytes(c);q.write_bytes(o.encode([0]*len(args)));self.assertNotEqual(run().returncode,0)
   self.assertNotEqual(subprocess.run(['./native',str(p)],capture_output=True).returncode,0)
