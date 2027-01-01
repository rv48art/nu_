import unittest,tempfile,os,socket,threading
from pathlib import Path
from unittest.mock import Mock
from bridge_listener import Listener
class Tests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            b=Mock()
            with Listener(d,b,os.getuid()) as l:
                t=threading.Thread(target=l.serve_once); t.start()
                with socket.socket(socket.AF_UNIX) as c:
                    c.settimeout(3); c.connect(d+'/bridge.sock'); c.sendall(b'{}'); c.shutdown(socket.SHUT_WR); self.assertIn(b'completed',c.recv(100))
                t.join(3); self.assertFalse(t.is_alive()); b.dispatch.assert_called_once_with({})
            self.assertFalse(Path(d,'bridge.sock').exists())
    def test_existing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d,'bridge.sock'); p.write_text('keep')
            with self.assertRaises(OSError): Listener(d,Mock(),os.getuid())
            self.assertEqual(p.read_text(),'keep')
    def test_public(self):
        with tempfile.TemporaryDirectory() as d:
            os.chmod(d,0o755)
            with self.assertRaises(PermissionError): Listener(d,Mock(),os.getuid())
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d, Listener(d,Mock(),os.getuid()) as l: self.assertFalse(l.serve_once(.01))
