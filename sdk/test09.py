import unittest,tempfile
from pathlib import Path
from patternkey import *
class PatternTests(unittest.TestCase):
 def setUp(self): self.key=secrets.token_bytes(32); self.blob=wrap(self.key,'test password')
 def test_backup(self): self.assertEqual(unwrap(wrap(unwrap(self.blob,'test password'),'backup'),'backup'),self.key)
 def test_wrong_password(self):
  with self.assertRaises(Exception): unwrap(self.blob,'wrong')
 def test_image(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'key.png'; image_key(self.blob,p); self.assertEqual(unwrap(read_image(p),'test password'),self.key)
 def test_file(self): self.assertEqual(open_sealed(seal(b'hello',self.key),self.key),b'hello')
 def test_tamper(self):
  b=bytearray(seal(b'hello',self.key)); b[-1]^=1
  with self.assertRaises(Exception): open_sealed(bytes(b),self.key)
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'file'; write_new(p,b'a')
   with self.assertRaises(FileExistsError): write_new(p,b'b')
if __name__=='__main__': unittest.main()
