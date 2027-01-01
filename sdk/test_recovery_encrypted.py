import tempfile, unittest, os
from pathlib import Path
import recovery_encrypted as e
import recovery_records as r
P='a strong test password'
class Encrypted(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            k=e.secret(d,P,initialize=True)
            self.assertEqual(k,e.secret(d,P)); self.assertNotIn(k,(Path(d)/e.NAME).read_bytes())
            with self.assertRaises(FileExistsError): e.secret(d,P,initialize=True)
    def test_wrong_password(self):
        with tempfile.TemporaryDirectory() as d:
            e.secret(d,P,initialize=True)
            with self.assertRaises(Exception): e.secret(d,'incorrect password')
    def test_cleanup(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as p:
            k=e.secret(d,P,initialize=True); pid=os.fork()
            if pid==0:
                with r.staging(p,k): os._exit(0)
            os.waitpid(pid,0)
            self.assertEqual(len(e.startup(d,p,P)),1)
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            e.secret(d,P,initialize=True); os.chmod(Path(d)/e.NAME,0o644)
            with self.assertRaises(PermissionError): e.secret(d,P)
