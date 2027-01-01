import unittest,tempfile,tarfile,io
from pathlib import Path
import foldervault as f,vault
class FolderTests(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); s=p/'source'; s.mkdir(); (s/'empty').mkdir(); (s/'你好').write_bytes(b'abc'*1000000); k=b'x'*32
   f.seal(s,p/'vault',k); f.unlock(p/'vault',p/'out',k)
   self.assertEqual((p/'out'/'你好').read_bytes(),(s/'你好').read_bytes()); self.assertTrue((p/'out'/'empty').is_dir())
   with self.assertRaises(FileExistsError): f.unlock(p/'vault',p/'out',k)
 def test_traversal(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); k=b'x'*32
   with tarfile.open(p/'bad','w') as t:
    m=tarfile.TarInfo('../escape'); m.size=1; t.addfile(m,io.BytesIO(b'x'))
   vault.transform(p/'bad',p/'vault',k)
   with self.assertRaises(ValueError): f.unlock(p/'vault',p/'out',k)
   self.assertFalse((p/'out').exists())
 def test_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); s=p/'source'; s.mkdir(); (s/'link').symlink_to('/etc/passwd')
   with self.assertRaises(ValueError): f.seal(s,p/'vault',b'x'*32)
