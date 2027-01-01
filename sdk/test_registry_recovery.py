import unittest,tempfile,secrets
from pathlib import Path
from credentials import Registry
from credential_store import save
from credential_guard import digest
from registry_recovery import prepare,recover,pending
class RecoveryTests(unittest.TestCase):
    def test_interruption(self):
        for commit in (False,True):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'r'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); r=Registry(k); r.entries={'a'*64:'active','b'*64:'active'}; save(r,p,a); old=digest(p)
                new=prepare(p,a,k,old,lambda r:r.revoke('a'*64))
                self.assertEqual(digest(p),old)
                with self.assertRaises(ValueError): prepare(p,a,k,old,lambda r:None)
                pin=new if commit else old
                self.assertEqual(recover(p,a,k,pin).entries['a'*64],'revoked' if commit else 'active')
                self.assertFalse(pending(p).exists()); self.assertEqual(digest(p),pin)
                self.assertEqual(recover(p,a,k,pin).entries['b'*64],'active')
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); r=Registry(k); r.entries={'a'*64:'active','b'*64:'active'}; save(r,p,a); old=digest(p)
            new=prepare(p,a,k,old,lambda r:r.revoke('a'*64)); pending(p).write_bytes(b'bad')
            with self.assertRaises(ValueError): recover(p,a,k,new)
            self.assertEqual(digest(p),old)
