import unittest,tempfile,secrets
from pathlib import Path
from admin_recovery import backup,recover
from credential_store import save
from credential_guard import read,digest
from credentials import Registry
from cryptography.exceptions import InvalidTag
class AdminRecoveryTests(unittest.TestCase):
    def test_recover_registry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'backup'; r=Path(d)/'registry'; a=secrets.token_bytes(32); k=secrets.token_bytes(32); reg=Registry(k); reg.entries={'a'*64:'active','b'*64:'revoked'}; save(reg,r,a)
            backup(a,'independent password',p)
            self.assertEqual(read(r,recover(p,'independent password'),k,digest(r)).entries,reg.entries)
            with self.assertRaises(InvalidTag): recover(p,'incorrect password')
            with self.assertRaises(FileExistsError): backup(a,'independent password',p)
    def test_tampering_and_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'backup'; backup(secrets.token_bytes(32),'independent password',p); b=p.read_bytes(); p.write_bytes(b[:-1]+bytes([b[-1]^1]))
            with self.assertRaises(InvalidTag): recover(p,'independent password')
            p.chmod(0o644)
            with self.assertRaises(ValueError): recover(p,'independent password')
