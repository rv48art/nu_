import unittest, threading
from session_guard import SessionGate, SessionMonitor, SessionLocked
class MonitorTests(unittest.TestCase):
    def test_removal(self):
        removed=threading.Event()
        def verify():
            if removed.is_set(): raise OSError('removed')
        gate=SessionGate(verify)
        with SessionMonitor(gate,.01) as monitor:
            removed.set(); self.assertTrue(monitor.locked.wait(2))
            with self.assertRaises(SessionLocked): gate.check()
    def test_timeout(self):
        gate=SessionGate(lambda:None,.05)
        with SessionMonitor(gate,.01) as monitor:
            self.assertTrue(monitor.locked.wait(2))
    def test_close(self):
        gate=SessionGate(lambda:None)
        with SessionMonitor(gate,.01): pass
        with self.assertRaises(SessionLocked): gate.check()
    def test_invalid(self):
        for value in (0,-1,True,float('inf')):
            with self.assertRaises(ValueError): SessionMonitor(None,value)
