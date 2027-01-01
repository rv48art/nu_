import unittest,tempfile,os
from pathlib import Path
from unittest.mock import patch
from patternkey import wrap,write_new
from storageauth import authenticate
from cryptography.exceptions import InvalidTag
class Storage(unittest.TestCase):
 def test_auth(self):
  with tempfile.TemporaryDirectory() as d, patch('storageauth.verify_mount',return_value=Path(d)):
   p=Path(d)/'personal.hkey'; write_new(p,wrap(b'x'*32,'password-12345'))
   self.assertEqual(authenticate(d,'password-12345'),b'x'*32)
   with self.assertRaises(InvalidTag): authenticate(d,'wrong')
   p.chmod(0o644)
   with self.assertRaises(ValueError): authenticate(d,'password-12345')
 def test_symlink(self):
  with tempfile.TemporaryDirectory() as d, patch('storageauth.verify_mount',return_value=Path(d)):
   (Path(d)/'personal.hkey').symlink_to('/dev/null')
   with self.assertRaises(OSError): authenticate(d,'password-12345')
 def test_fifo(self):
  with tempfile.TemporaryDirectory() as d, patch('storageauth.verify_mount',return_value=Path(d)):
   os.mkfifo(Path(d)/'personal.hkey',0o600)
   with self.assertRaises(ValueError): authenticate(d,'password-12345')
