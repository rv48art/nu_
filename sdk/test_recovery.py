import unittest,tempfile
from pathlib import Path
import patternkey,recovery,vault
class RecoveryTests(unittest.TestCase):
    def test_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); key=b'x'*32; old='original password'; new='different password'
            patternkey.write_new(p/'old.hpk',patternkey.wrap(key,old))
            (p/'plain').write_bytes(b'project'); vault.transform(p/'plain',p/'sealed',key)
            recovery.rewrap(p/'old.hpk',p/'backup.png',old,new)
            restored=patternkey.unwrap(patternkey.load(p/'backup.png'),new)
            vault.transform(p/'sealed',p/'restored',restored,True)
            self.assertEqual((p/'restored').read_bytes(),b'project')
            with self.assertRaises(Exception): patternkey.unwrap(patternkey.load(p/'backup.png'),old)
            with self.assertRaises(FileExistsError): recovery.rewrap(p/'old.hpk',p/'backup.png',old,new)
            recovery.rewrap(p/'backup.png',p/'new.hpk',new,old)
            self.assertEqual(patternkey.unwrap(patternkey.load(p/'new.hpk'),old),key)
    def test_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); patternkey.write_new(p/'old',patternkey.wrap(b'x'*32,'original password'))
            for old,new in [('wrong','different password'),('original password','short'),('original password','original password')]:
                with self.assertRaises(Exception): recovery.rewrap(p/'old',p/'new',old,new)
                self.assertFalse((p/'new').exists())
