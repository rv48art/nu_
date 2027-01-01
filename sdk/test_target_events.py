import unittest, threading
from unittest.mock import Mock
from storage_events import removal, StorageEvents
class TargetTests(unittest.TestCase):
    def test_target(self):
        self.assertTrue(removal(b'ACTION=remove\0SUBSYSTEM=block\0DEVNAME=sdb1\0',{b'sdb1'}))
    def test_unrelated(self):
        self.assertFalse(removal(b'ACTION=remove\0SUBSYSTEM=block\0DEVNAME=sdc\0',{b'sdb1'}))
    def test_ambiguous(self):
        self.assertTrue(removal(b'ACTION=remove\0SUBSYSTEM=block\0',{b'sdb1'}))
    def test_invalid(self):
        for value in ([], 'sdb', [b'/dev/sdb'], [b'']):
            with self.assertRaises(ValueError): StorageEvents(Mock(),devices=value)
    def test_loop(self):
        w=StorageEvents.__new__(StorageEvents); w.gate=Mock(); w.stop=threading.Event(); w.sock=Mock(); w.devices={b'sdb'}
        w.sock.recvfrom.side_effect=[(b'ACTION=remove\0SUBSYSTEM=block\0DEVNAME=sdc\0',(0,1)),(b'ACTION=remove\0SUBSYSTEM=block\0DEVNAME=sdb\0',(0,1))]
        w.run(); w.gate.lock.assert_called_once(); self.assertEqual(w.sock.recvfrom.call_count,2)
