import tempfile, unittest, os
from pathlib import Path
from recovery_records import cleanup, token, MARKER, RecoveryCancelled
class CancelTests(unittest.TestCase):
    def test_cancel_before_delete(self):
        with tempfile.TemporaryDirectory() as parent:
            p=Path(parent)/'.harudots-recovery-test'; p.mkdir(mode=0o700)
            key=b'x'*32
            m=p/MARKER; m.write_bytes(token(key,p.name,p.stat(),Path(parent).stat())); m.chmod(0o600)
            calls=[]
            def check():
                calls.append(1)
                if len(calls)==2: raise PermissionError('locked')
            with self.assertRaises(RecoveryCancelled): cleanup(parent,key,checkpoint=check)
            self.assertTrue(p.exists())
            self.assertEqual(cleanup(parent,key),[p.name])
    def test_cancel_at_entry(self):
        with tempfile.TemporaryDirectory() as parent:
            p=Path(parent)/'.harudots-recovery-test'; p.mkdir(mode=0o700)
            def check(): raise PermissionError('locked')
            with self.assertRaises(PermissionError): cleanup(parent,b'x'*32,checkpoint=check)
            self.assertTrue(p.exists())
