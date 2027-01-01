import unittest,tempfile,pathlib,os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import signed_registry as sr,trust
class RegistryProtection(unittest.TestCase):
 def test_permissions(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'registry'; k=Ed25519PrivateKey.generate(); r=sr.Registry(p,trust.public_bytes(k)); a={'sequence':1,'entries':{}}; r.accept(a,sr.sign(k,a)); self.assertEqual(r.read(),a); p.chmod(0o644)
   with self.assertRaises(ValueError): r.read()
 def test_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'registry'; k=Ed25519PrivateKey.generate(); r=sr.Registry(p,trust.public_bytes(k)); p.symlink_to('missing'); a={'sequence':1,'entries':{}}
   with self.assertRaises(OSError): r.accept(a,sr.sign(k,a))
 def test_size(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'registry'; p.write_bytes(b'x'*(4*1024*1024+1)); p.chmod(0o600); r=sr.Registry(p,b'x'*32)
   with self.assertRaisesRegex(ValueError,'too large'): r.read()
