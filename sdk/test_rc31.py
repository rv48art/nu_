import unittest,tempfile,pathlib,copy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import signed_registry as sr,trust,publishers,language5,isolated
class IsolationTests(unittest.TestCase):
 def test_execution(self):
  with tempfile.TemporaryDirectory() as d:
   root=Ed25519PrivateKey.generate(); k=Ed25519PrivateKey.generate(); p=publishers.Publishers(pathlib.Path(d)/'p'); i=p.add(trust.public_bytes(k),'Haru'); r=sr.Registry(pathlib.Path(d)/'r',trust.public_bytes(root)); a={'sequence':1,'entries':p.entries}; r.accept(a,sr.sign(root,a))
   b=language5.compile('print(42)'); s=trust.sign(k,'executable',b)
   result=isolated.execute(r,i,b,s,'native'); self.assertEqual((result.returncode,result.stdout),(0,b'42\n'))
   with self.assertRaises(InvalidSignature): isolated.execute(r,i,b+b'x',s,'native')
   with self.assertRaises(ValueError): isolated.execute(r,i,b'x'*(isolated.MAX_PROGRAM+1),s,'native')
   a['sequence']=2; a['entries'][i]['revoked']=True; r.accept(a,sr.sign(root,a))
   with self.assertRaises(ValueError): isolated.execute(r,i,b,s,'native')
