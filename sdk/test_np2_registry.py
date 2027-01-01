import unittest,tempfile,pathlib,subprocess
import schema_executable as s, operand_extended as o,directlex,trust,secure
from shared_parameters import Registry
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
class NativeRegistry(unittest.TestCase):
 def test_registry_signed(self):
  args=[v for i in range(200) for v in (0,i)]+[0]
  raw=directlex.assemble(dict(version=7,dictionary=directlex.digest(7),constants=[4],code=[[1,0] if j==0 else [3,i] for i in range(200) for j in range(2)]+[[1,0],[11],[0]]))
  r=Registry([(1,1,args),(1,2,args)])
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d); p=root/'program'; pub=root/'pub'; sig=root/'sig'; key=Ed25519PrivateKey.generate();pub.write_bytes(trust.public_bytes(key))
   for version in (1,2):
    c=s.encode(raw,r,[(1,version)]);self.assertTrue(c.startswith(b'NP2'))
    q=root/(r.fingerprint(1,version).hex()+'.bin');q.write_bytes(o.encode(args))
    for mode,data in [([],c),(['--trusted',str(pub),str(sig)],c),(['--trusted-secure',str(pub),str(sig)],secure.pack(c,1,'password'))]:
     p.write_bytes(data);sig.write_bytes(trust.sign(key,'executable',data))
     def run():return subprocess.run(['./native','--schema-dir',d,*mode,str(p)],input=b'password',capture_output=True,timeout=10)
     self.assertEqual((run().returncode,run().stdout),(0,b'4\n'))
     q.write_bytes(o.encode([0]*len(args)));self.assertNotEqual(run().returncode,0);q.write_bytes(o.encode(args))
     if mode:
      sig.write_bytes(bytes(64));self.assertNotEqual(run().returncode,0)
    q.unlink();self.assertNotEqual(run().returncode,0)
