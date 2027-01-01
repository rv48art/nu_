import os,tempfile,unittest
from pathlib import Path
import recovery_records as r
class Records(unittest.TestCase):
    def test_orphan(self):
        with tempfile.TemporaryDirectory() as p:
            pid=os.fork()
            if pid==0:
                with r.staging(p,b'a'*32): os._exit(0)
            os.waitpid(pid,0)
            fake=Path(p)/(r.PREFIX+'fake'); fake.mkdir(mode=0o700)
            self.assertEqual(r.cleanup(p,b'b'*32),[])
            self.assertEqual(len(r.cleanup(p,b'a'*32)),1)
            self.assertTrue(fake.exists())
    def test_active(self):
        with tempfile.TemporaryDirectory() as p:
            with r.staging(p,b'a'*32):
                with self.assertRaises(BlockingIOError): r.cleanup(p,b'a'*32)
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as p:
            os.chmod(p,0o755)
            with self.assertRaises(PermissionError): r.cleanup(p,b'a'*32)
