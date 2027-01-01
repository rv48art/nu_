import unittest,tempfile,pathlib,multiprocessing,os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import signed_registry as sr,trust

def update(path,root,obj,sig,q):
    try: sr.Registry(path,root).accept(obj,sig); q.put('accepted')
    except ValueError: q.put('rejected')

@unittest.skipUnless(os.name=='posix','POSIX lock')
class RegistryConcurrency(unittest.TestCase):
    def test_concurrent_same_sequence(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'registry'; k=Ed25519PrivateKey.generate(); root=trust.public_bytes(k)
            obj={'sequence':1,'entries':{}}; sig=sr.sign(k,obj)
            ctx=multiprocessing.get_context('spawn'); q=ctx.Queue()
            workers=[ctx.Process(target=update,args=(p,root,obj,sig,q)) for _ in range(4)]
            for w in workers: w.start()
            for w in workers: w.join(5); self.assertEqual(w.exitcode,0)
            self.assertEqual(sorted(q.get(timeout=2) for _ in workers),['accepted','rejected','rejected','rejected'])
            self.assertEqual(sr.Registry(p,root).read(),obj)
            q.close(); q.join_thread()
    def test_unsafe_lock(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'registry'; k=Ed25519PrivateKey.generate(); obj={'sequence':1,'entries':{}}
            lock=pathlib.Path(str(p)+'.lock'); lock.write_text(''); lock.chmod(0o666)
            with self.assertRaises(ValueError): sr.Registry(p,trust.public_bytes(k)).accept(obj,sr.sign(k,obj))
            self.assertFalse(p.exists())
