import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from patternkey import wrap, write_new
from credentials import Registry
from credential_store import save
from credential_guard import digest, update
from storageauth import authenticate_managed

class ManagedStorage(unittest.TestCase):
 def test_policy(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); mount=root/'usb'; mount.mkdir(); path=root/'registry'; key=b'k'*32; secret=b's'*32; pw='password-12345'
   blob=wrap(key,pw); backup=wrap(key,pw); unknown=wrap(key,pw)
   reg=Registry(key); ident=reg.enroll(blob,pw); reg.enroll(backup,pw); save(reg,path,secret); pin=digest(path)
   f=mount/'personal.hkey'; write_new(f,blob)
   with patch('storageauth.verify_mount',return_value=mount):
    def auth(p=pin,s=secret): return authenticate_managed(mount,pw,path,s,p)
    self.assertEqual(auth(),key)
    with self.assertRaises(Exception): auth(s=b'z'*32)
    newpin=update(path,secret,key,pin,lambda r:r.revoke(ident))
    with self.assertRaisesRegex(ValueError,'snapshot mismatch'): auth()
    with self.assertRaisesRegex(ValueError,'not authorised'): auth(newpin)
    f.write_bytes(unknown)
    with self.assertRaisesRegex(ValueError,'not authorised'): auth(newpin)
    f.write_bytes(backup); self.assertEqual(auth(newpin),key)
