import unittest,tempfile,secrets,concurrent.futures
from pathlib import Path
from credentials import Registry
from credential_store import save
from credential_guard import digest,read,update
class GuardTests(unittest.TestCase):
    def test_rollback_and_transition(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); r=Registry(k); r.entries={'a'*64:'active','b'*64:'active'}; save(r,p,a); old=p.read_bytes(); pin=digest(p)
            new=update(p,a,k,pin,lambda r:r.revoke('a'*64))
            self.assertEqual(read(p,a,k,new).entries['a'*64],'revoked')
            with self.assertRaises(ValueError): update(p,a,k,new,lambda r:r.entries.update({'a'*64:'active'}))
            p.write_bytes(old)
            with self.assertRaises(ValueError): read(p,a,k,new)
    def test_concurrent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r'; k=secrets.token_bytes(32); a=secrets.token_bytes(32); r=Registry(k); r.entries={'a'*64:'active','b'*64:'active'}; save(r,p,a); pin=digest(p)
            def run(i):
                try: return update(p,a,k,pin,lambda r:r.revoke('a'*64))
                except ValueError: return None
            with concurrent.futures.ThreadPoolExecutor(4) as e: results=list(e.map(run,range(4)))
            self.assertEqual(sum(x is not None for x in results),1)
