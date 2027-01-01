import unittest,tempfile,os
from pathlib import Path
import bulkrotation,vault
class BulkTests(unittest.TestCase):
    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a,b=os.urandom(32),os.urandom(32)
            (p/'plain').write_bytes(b'hello'); vault.transform(p/'plain',p/'good',a); (p/'bad').write_bytes(b'bad')
            original=(p/'good').read_bytes()
            r=bulkrotation.migrate([p/'good',p/'bad'],p/'out',a,b)
            self.assertFalse(r['complete']); self.assertEqual(r['results'][0]['status'],'verified'); self.assertFalse((p/'out/bad').exists())
            vault.transform(p/'out/good',p/'restored',b,True); self.assertEqual((p/'restored').read_bytes(),b'hello'); self.assertEqual((p/'good').read_bytes(),original)
    def test_complete_and_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a,b=os.urandom(32),os.urandom(32); (p/'plain').write_bytes(b'')
            vault.transform(p/'plain',p/'one',a); vault.transform(p/'plain',p/'two',a)
            self.assertTrue(bulkrotation.migrate([p/'one',p/'two'],p/'out',a,b)['complete'])
            with self.assertRaises(FileExistsError): bulkrotation.migrate([p/'one'],p/'out',a,b)
            with self.assertRaises(ValueError): bulkrotation.migrate([p/'one',p/'one'],p/'other',a,b)
            self.assertFalse((p/'other').exists())
