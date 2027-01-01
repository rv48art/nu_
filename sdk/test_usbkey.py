import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import usbkey
from patternkey import unwrap
class USB(unittest.TestCase):
 def test_unmounted(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError): usbkey.verify_mount(d)
 def test_plain_mount(self):
  with tempfile.TemporaryDirectory() as d, patch('usbkey.os.path.ismount',return_value=True), patch('usbkey.run',side_effect=[json.dumps({'filesystems':[{'source':'/dev/sdb1','target':d}]}),json.dumps({'blockdevices':[{'type':'part','fstype':'ext4','tran':'usb'}]})]):
   with self.assertRaises(ValueError): usbkey.verify_mount(d)
 def test_encrypted_mount(self):
  with tempfile.TemporaryDirectory() as d, patch('usbkey.os.path.ismount',return_value=True), patch('usbkey.run',side_effect=[json.dumps({'filesystems':[{'source':'/dev/mapper/key','target':d}]}),json.dumps({'blockdevices':[{'type':'crypt','fstype':'ext4','children':[{'type':'part','fstype':'crypto_LUKS','children':[{'type':'disk','tran':'usb'}]}]}]})]):
   self.assertEqual(usbkey.verify_mount(d),Path(d))
 def test_provision_and_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d, patch('usbkey.verify_mount',return_value=Path(d)):
   p=usbkey.provision(d,'long-password-123'); self.assertEqual(len(unwrap(p.read_bytes(),'long-password-123')),32)
   with self.assertRaises(FileExistsError): usbkey.provision(d,'long-password-123')
if __name__=='__main__': unittest.main()
