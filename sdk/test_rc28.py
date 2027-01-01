import unittest,tempfile,pathlib,subprocess
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import trust,language5,secure
class TrustedExecution(unittest.TestCase):
 def test_native(self):
  k=Ed25519PrivateKey.generate(); raw=language5.compile('print(42)')
  with tempfile.TemporaryDirectory() as d:
   p,s,b=[pathlib.Path(d)/x for x in ('pub','sig','program')]
   p.write_bytes(trust.public_bytes(k))
   for mode,data in [('--trusted',raw),('--trusted-secure',secure.pack(raw,1,'password'))]:
    b.write_bytes(data);s.write_bytes(trust.sign(k,'executable',data))
    def run():return subprocess.run(['./native',mode,str(p),str(s),str(b)],input=b'password',capture_output=True,timeout=10)
    r=run();self.assertEqual((r.returncode,r.stdout),(0,b'42\n'),r.stderr)
    for bad in [trust.sign(k,'release',data),bytes(64),b'']:
     s.write_bytes(bad);r=run();self.assertEqual((r.returncode,r.stdout),(1,b''))
    s.write_bytes(trust.sign(k,'executable',data));b.write_bytes(data+b'x');self.assertEqual(run().returncode,1)
    b.write_bytes(data);p.write_bytes(trust.public_bytes(Ed25519PrivateKey.generate()));self.assertEqual(run().returncode,1);p.write_bytes(trust.public_bytes(k))
