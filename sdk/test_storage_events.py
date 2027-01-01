import unittest
from unittest.mock import Mock
from storage_events import removal, StorageEvents
import threading
class Tests(unittest.TestCase):
    def test_parse(self):
        self.assertTrue(removal(b'ACTION=remove\0SUBSYSTEM=block\0'))
        self.assertFalse(removal(b'ACTION=add\0SUBSYSTEM=block\0'))
        self.assertFalse(removal(b'ACTION=remove\0SUBSYSTEM=usb\0'))
    def test_kernel(self):
        w=StorageEvents.__new__(StorageEvents); w.gate=Mock(); w.stop=threading.Event(); w.sock=Mock()
        w.sock.recvfrom.side_effect=[(b'ACTION=remove\0SUBSYSTEM=block\0',(123,1)),(b'ACTION=remove\0SUBSYSTEM=block\0',(0,1))]
        w.run(); w.gate.lock.assert_called_once(); self.assertEqual(w.sock.recvfrom.call_count,2)
    def test_failure(self):
        w=StorageEvents.__new__(StorageEvents); w.gate=Mock(); w.stop=threading.Event(); w.sock=Mock(); w.sock.recvfrom.side_effect=OSError()
        w.run(); w.gate.lock.assert_called_once()
