import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
import storage_identity as s
U='12345678-1234-4321-8765-123456789abc'
class Identity(unittest.TestCase):
 def check(self, nodes, expected=U):
  with tempfile.TemporaryDirectory() as d, patch('storage_identity.verify_mount',return_value=Path(d)), patch('storage_identity.run',side_effect=[json.dumps({'filesystems':[{'source':'/dev/mapper/key','target':d}]}),json.dumps({'blockdevices':nodes})]):
   s.require(d,expected)
 def chain(self):
  return [{'type':'crypt','children':[{'fstype':'crypto_LUKS','uuid':U,'tran':'usb'}]}]
 def test_valid(self): self.check(self.chain())
 def test_wrong(self):
  with self.assertRaises(ValueError): self.check(self.chain(),'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
 def test_plain(self):
  with self.assertRaises(ValueError): self.check([{'tran':'usb','fstype':'ext4'}])
 def test_ambiguous(self):
  c=self.chain(); c[0]['children'].append({'fstype':'crypto_LUKS','uuid':'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'})
  with self.assertRaises(ValueError): self.check(c)
 def test_bad_uuid(self):
  with self.assertRaises(ValueError): self.check(self.chain(),'invalid')
