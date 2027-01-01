import unittest
from unittest.mock import Mock, patch
from session_guard import SessionGate, SessionLocked
from managed_vault import operate_monitored
class TestSession(unittest.TestCase):
 def setUp(self):
  self.now=0; self.verify=Mock(); self.g=SessionGate(self.verify,10,clock=lambda:self.now)
 def test_expiry(self):
  self.now=10
  with self.assertRaises(SessionLocked): self.g.check()
  with self.assertRaises(SessionLocked): self.g.activity()
 def test_activity(self):
  self.now=9; self.g.activity(); self.now=18; self.g.check()
 def test_removal(self):
  self.verify.side_effect=OSError()
  with self.assertRaises(SessionLocked): self.g.check()
  self.verify.side_effect=None
  with self.assertRaises(SessionLocked): self.g.check()
 def test_manual(self):
  self.g.lock()
  with self.assertRaises(SessionLocked): self.g.check()
 def test_managed_reject(self):
  self.g.lock()
  with patch('managed_vault.read_credential') as read:
   with self.assertRaises(SessionLocked): operate_monitored('m','p','r',b'a','d','s','t',expected_uuid='12345678-1234-1234-1234-123456789abc',session=self.g)
   read.assert_not_called()
