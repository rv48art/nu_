import tempfile, unittest, os
from pathlib import Path
import recovery_startup as l
import recovery_encrypted as e
import recovery_migration as m
import recovery_records as r
P='a strong test password'
class Migration(unittest.TestCase):
    def test_preserves_key_and_records(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as p:
            k=l.secret(d,initialize=True)
            pid=os.fork()
            if pid==0:
                with r.staging(p,k): os._exit(0)
            os.waitpid(pid,0)
            m.migrate(d,P)
            self.assertEqual(e.secret(d,P),k)
            self.assertEqual(l.secret(d),k)
            self.assertEqual(len(e.startup(d,p,P)),1)
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            l.secret(d,initialize=True); e.secret(d,P,initialize=True)
            before=(Path(d)/e.NAME).read_bytes()
            with self.assertRaises(FileExistsError): m.migrate(d,P)
            self.assertEqual(before,(Path(d)/e.NAME).read_bytes())
            self.assertFalse(list(Path(d).glob('.migration-*')))
    def test_missing_and_short(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError): m.migrate(d,P)
            l.secret(d,initialize=True)
            with self.assertRaises(ValueError): m.migrate(d,'short')
            self.assertFalse((Path(d)/e.NAME).exists())
    def test_unsafe_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            l.secret(d,initialize=True); os.chmod(Path(d)/l.NAME,0o644)
            with self.assertRaises(PermissionError): m.migrate(d,P)
            self.assertFalse((Path(d)/e.NAME).exists())
