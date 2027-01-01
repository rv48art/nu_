import unittest,tempfile,pathlib,copy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import signed_registry as sr,trust,publishers,language5
class RegistryTests(unittest.TestCase):
 def test_updates(self):
  with tempfile.TemporaryDirectory() as d:
   root=Ed25519PrivateKey.generate(); k=Ed25519PrivateKey.generate(); p=publishers.Publishers(pathlib.Path(d)/'p'); i=p.add(trust.public_bytes(k),'Haru'); r=sr.Registry(pathlib.Path(d)/'r',trust.public_bytes(root)); a={'sequence':1,'entries':p.entries}; sig=sr.sign(root,a); r.accept(a,sig)
   b=language5.compile('print(42)'); s=trust.sign(k,'executable',b); self.assertEqual(r.execute(i,b,s,'native').stdout,b'42\n')
   with self.assertRaises(ValueError): r.accept(a,sig)
   c=copy.deepcopy(a); c['sequence']=2;c['entries'][i]['revoked']=True
   with self.assertRaises(InvalidSignature): r.accept(c,sig)
   r.accept(c,sr.sign(root,c))
   with self.assertRaises(ValueError): r.execute(i,b,s,'native')
   a['sequence']=3
   with self.assertRaises(ValueError): r.accept(a,sr.sign(root,a))
 def test_wrong_root(self):
  with tempfile.TemporaryDirectory() as d:
   k=Ed25519PrivateKey.generate(); r=sr.Registry(pathlib.Path(d)/'r',trust.public_bytes(k)); a={'sequence':1,'entries':{}}
   with self.assertRaises(InvalidSignature): r.accept(a,sr.sign(Ed25519PrivateKey.generate(),a))
