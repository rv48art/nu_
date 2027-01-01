import unittest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import trust,dictionary,directlex
class TrustTests(unittest.TestCase):
 def test_release(self):
  k=Ed25519PrivateKey.generate(); p=trust.public_bytes(k); s=trust.sign(k,'release',b'archive')
  trust.verify(p,'release',b'archive',s)
  for kind,data in [('release',b'changed'),('dictionary',b'archive')]:
   with self.assertRaises(InvalidSignature): trust.verify(p,kind,data,s)
  with self.assertRaises(InvalidSignature): trust.verify(trust.public_bytes(Ed25519PrivateKey.generate()),'release',b'archive',s)
 def test_dictionary(self):
  k=Ed25519PrivateKey.generate(); p=trust.public_bytes(k)
  obj=dict(name='example',version=1,base=directlex.digest(6),aliases={'output':11})
  s=trust.sign(k,'dictionary',dictionary.canonical(obj))
  self.assertEqual(trust.trusted_dictionary(obj,s,p),{'output':11})
  obj['aliases']['output']=12
  with self.assertRaises(InvalidSignature): trust.trusted_dictionary(obj,s,p)
