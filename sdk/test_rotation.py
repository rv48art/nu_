import unittest,tempfile,os
from pathlib import Path
from cryptography.exceptions import InvalidTag
import rotation,vault
class RotationTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a,b=os.urandom(32),os.urandom(32)
            for size in (0, vault.CHUNK+17):
                data=os.urandom(size); (p/'plain').write_bytes(data)
                vault.transform(p/'plain',p/'old',a); original=(p/'old').read_bytes()
                rotation.rotate(p/'old',p/'new',a,b)
                vault.transform(p/'new',p/'restored',b,True)
                self.assertEqual((p/'restored').read_bytes(),data)
                self.assertEqual((p/'old').read_bytes(),original)
                with self.assertRaises(InvalidTag): vault.transform(p/'new',p/'bad',a,True)
                for name in ('old','new','restored'): (p/name).unlink()
    def test_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a,b=os.urandom(32),os.urandom(32)
            (p/'plain').write_bytes(b'hello'); vault.transform(p/'plain',p/'old',a)
            with self.assertRaises(ValueError): rotation.rotate(p/'old',p/'new',a,a)
            with self.assertRaises(InvalidTag): rotation.rotate(p/'old',p/'new',b,a)
            self.assertFalse((p/'new').exists())
            (p/'new').write_bytes(b'keep')
            with self.assertRaises(FileExistsError): rotation.rotate(p/'old',p/'new',a,b)
            self.assertEqual((p/'new').read_bytes(),b'keep')
            raw=(p/'old').read_bytes(); (p/'old').write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            with self.assertRaises(InvalidTag): rotation.rotate(p/'old',p/'bad',a,b)
            self.assertFalse((p/'bad').exists()); self.assertFalse(list(p.glob('.harurotate-*')))
