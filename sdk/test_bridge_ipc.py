import unittest,socket,threading,os,json
from unittest.mock import Mock
from bridge_ipc import serve_connection
from bridge_permissions import Bridge,Grant
class Tests(unittest.TestCase):
    def run_request(self,data,uid=None):
        a,b=socket.socketpair(); op=Mock(); bridge=Bridge(op,[Grant('/a','/b')]); t=threading.Thread(target=serve_connection,args=(a,bridge,os.getuid() if uid is None else uid)); t.start()
        with b:
            b.settimeout(4)
            try: b.sendall(data); b.shutdown(socket.SHUT_WR)
            except OSError: pass
            result=b.recv(1024)
        t.join(4); self.assertFalse(t.is_alive()); return result,op
    def test_allowed(self):
        r,op=self.run_request(b'{"source":"/a","destination":"/b","decrypt":false,"folder":false}'); self.assertIn(b'completed',r); op.assert_called_once()
    def test_denied(self):
        r,op=self.run_request(b'{"source":"/a","destination":"/c","decrypt":false,"folder":false}'); self.assertIn(b'rejected',r); op.assert_not_called()
    def test_duplicate(self):
        r,op=self.run_request(b'{"source":"/a","source":"/b"}'); self.assertIn(b'rejected',r); op.assert_not_called()
    def test_oversize(self):
        r,op=self.run_request(b'x'*8193); self.assertIn(b'rejected',r); op.assert_not_called()
    def test_peer(self):
        r,op=self.run_request(b'{}',os.getuid()+1); self.assertIn(b'rejected',r); op.assert_not_called()
