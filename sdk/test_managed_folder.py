import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from patternkey import wrap
from credentials import Registry
from credential_store import save
from credential_guard import digest,update
from managed_vault import operate
class ManagedFolder(unittest.TestCase):
 def test_folder(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); key=b'k'*32; secret=b's'*32; pw='password-12345'; blob=wrap(key,pw); backup=wrap(key,pw)
   reg=Registry(key); ident=reg.enroll(blob,pw); reg.enroll(backup,pw); path=p/'registry'; save(reg,path,secret); pin=digest(path)
   src=p/'source'; src.mkdir(); (src/'empty').mkdir(); (src/'你好').write_bytes(b'hello'); enc=p/'encrypted'; out=p/'output'
   with patch('managed_vault.read_credential',return_value=blob):
    def op(a,b,dec=False,pin=pin): return operate(p,pw,path,secret,pin,a,b,decrypt=dec,folder=True)
    self.assertIsNone(op(src,enc)); self.assertIsNone(op(enc,out,True)); self.assertEqual((out/'你好').read_bytes(),b'hello'); self.assertTrue((out/'empty').is_dir())
    with self.assertRaises(FileExistsError): op(enc,out,True)
    newpin=update(path,secret,key,pin,lambda r:r.revoke(ident))
    with self.assertRaisesRegex(ValueError,'snapshot mismatch'): op(enc,p/'denied',True)
    with self.assertRaisesRegex(ValueError,'not authorised'): op(enc,p/'denied',True,newpin)
    self.assertFalse((p/'denied').exists())
