import os,tempfile,unittest
from pathlib import Path
import recovery_startup as s
import recovery_records as r
class Startup(unittest.TestCase):
    def test_persistent(self):
        with tempfile.TemporaryDirectory() as p:
            k=s.secret(p,initialize=True); self.assertEqual(k,s.secret(p))
            with self.assertRaises(FileExistsError): s.secret(p,initialize=True)
    def test_missing(self):
        with tempfile.TemporaryDirectory() as p:
            with self.assertRaises(FileNotFoundError): s.secret(p)
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as p:
            s.secret(p,initialize=True); os.chmod(Path(p)/s.NAME,0o644)
            with self.assertRaises(PermissionError): s.secret(p)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as p:
            (Path(p)/s.NAME).symlink_to('/dev/zero')
            with self.assertRaises(OSError): s.secret(p)
    def test_startup(self):
        with tempfile.TemporaryDirectory() as state,tempfile.TemporaryDirectory() as p:
            k=s.secret(state,initialize=True); pid=os.fork()
            if pid==0:
                with r.staging(p,k): os._exit(0)
            os.waitpid(pid,0)
            fake=Path(p)/(r.PREFIX+'fake'); fake.mkdir(mode=0o700)
            self.assertEqual(len(s.startup(state,p)),1); self.assertTrue(fake.exists())
            self.assertEqual(s.startup(state,p),[])
            with r.staging(p,k):
                with self.assertRaises(BlockingIOError): s.startup(state,p)
