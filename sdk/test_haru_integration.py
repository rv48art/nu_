import unittest
from unittest.mock import patch
from contextlib import contextmanager
from session_guard import SessionGate, SessionLocked
from haru_integration import protected_vault
class Integration(unittest.TestCase):
    def open(self):
        return protected_vault('m','p','r',b'a','d',expected_uuid='u',recovery_provider=None,recovery_parent='parent')
    @patch('haru_integration.operate_monitored')
    @patch('haru_integration.guardian')
    def test_lifecycle(self,g,o):
        gate=SessionGate(lambda:None)
        g.return_value.__enter__.return_value=(gate,('old',))
        with self.open() as (operate,removed):
            self.assertEqual(removed,('old',))
            operate('src','dst',decrypt=True)
            o.assert_called_once_with('m','p','r',b'a','d','src','dst',expected_uuid='u',decrypt=True,folder=False,session=gate)
        with self.assertRaises(SessionLocked): operate('src','dst')
        self.assertEqual(o.call_count,1)
    @patch('haru_integration.operate_monitored')
    @patch('haru_integration.guardian')
    def test_failure(self,g,o):
        g.return_value.__enter__.side_effect=PermissionError()
        with self.assertRaises(PermissionError):
            with self.open(): self.fail()
        o.assert_not_called()
    @patch('haru_integration.guardian')
    def test_exception_locks(self,g):
        gate=SessionGate(lambda:None)
        g.return_value.__enter__.return_value=(gate,())
        with self.assertRaises(RuntimeError):
            with self.open(): raise RuntimeError()
        with self.assertRaises(SessionLocked): gate.check()
