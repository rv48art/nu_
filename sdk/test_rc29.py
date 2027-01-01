import unittest,tempfile,pathlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import publishers,trust,language5
class PublisherTests(unittest.TestCase):
 def test_persistence_revocation(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'registry.json'; r=publishers.Publishers(p); k=Ed25519PrivateKey.generate(); pub=trust.public_bytes(k); i=r.add(pub,'Haru'); r.save(); r=publishers.Publishers(p)
   sig=trust.sign(k,'release',b'abc'); r.verify(i,'release',b'abc',sig)
   with self.assertRaises(InvalidSignature): r.verify(i,'release',b'abd',sig)
   r.revoke(i);r.save();r=publishers.Publishers(p)
   with self.assertRaises(ValueError): r.verify(i,'release',b'abc',sig)
   with self.assertRaises(ValueError): r.add(pub,'again')
 def test_execution(self):
  with tempfile.TemporaryDirectory() as d:
   r=publishers.Publishers(pathlib.Path(d)/'registry'); k=Ed25519PrivateKey.generate(); i=r.add(trust.public_bytes(k),'Haru'); b=language5.compile('print(42)'); s=trust.sign(k,'executable',b)
   out=r.execute(i,b,s,'native');self.assertEqual((out.returncode,out.stdout),(0,b'42\n'))
   r.revoke(i)
   with self.assertRaises(ValueError): r.execute(i,b,s,'native')
