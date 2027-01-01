import unittest
from unittest.mock import patch, Mock
from storage_identity import event_devices
from storage_events import StorageEvents
U='12345678-1234-4321-8765-123456789abc'
class Topology(unittest.TestCase):
 def test_dependencies(self):
  with patch('storage_identity._topology',return_value=(U,[{'kname':'/dev/dm-0'},{'kname':'/dev/sdb1'},{'kname':'/dev/sdb'}])):
   self.assertEqual(event_devices('/mnt',U),{b'dm-0',b'sdb1',b'sdb'})
 def test_missing(self):
  with patch('storage_identity._topology',return_value=(U,[{}])):
   with self.assertRaises(ValueError): event_devices('/mnt',U)
 def test_wrong(self):
  with patch('storage_identity._topology',return_value=(U,[{'kname':'sdb'}])):
   with self.assertRaises(ValueError): event_devices('/mnt','aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
 def test_changed(self):
  gate=Mock()
  with patch('storage_identity.event_devices',side_effect=[frozenset({b'sdb'}),frozenset({b'sdc'})]),patch('storage_events.socket.socket') as sock:
   with self.assertRaises(ValueError): StorageEvents.for_volume(gate,'/mnt',U)
   gate.lock.assert_called_once(); sock.return_value.close.assert_called_once()
