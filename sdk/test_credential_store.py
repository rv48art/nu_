import unittest,tempfile,secrets,os
from pathlib import Path
from cryptography.exceptions import InvalidTag
from credentials import Registry
from credential_store import save,load
class StoreTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'registry'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); r=Registry(k)
            r.entries={'a'*64:'active','b'*64:'revoked'}; save(r,p,a)
            self.assertEqual(load(p,a,k).entries,r.entries)
            with self.assertRaises(InvalidTag): load(p,secrets.token_bytes(32),k)
            with self.assertRaises(ValueError): load(p,a,secrets.token_bytes(32))
            b=bytearray(p.read_bytes()); b[-1]^=1; p.write_bytes(b)
            with self.assertRaises(InvalidTag): load(p,a,k)
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'registry'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); save(Registry(k),p,a)
            q=Path(d)/'link'; q.symlink_to(p)
            with self.assertRaises(OSError): load(q,a,k)
            p.chmod(0o644)
            with self.assertRaises(ValueError): load(p,a,k)
