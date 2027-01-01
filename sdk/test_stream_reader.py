import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import foldervault,vault
class ReaderTests(unittest.TestCase):
 def test_no_tar(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); (p/'src').mkdir(); (p/'src'/'x').write_bytes(b'x'*(vault.CHUNK+9)); k=b'x'*32
   foldervault.seal(p/'src',p/'enc',k)
   with patch('vault.transform',side_effect=AssertionError): foldervault.unlock(p/'enc',p/'out',k)
   self.assertEqual((p/'out'/'x').read_bytes(),(p/'src'/'x').read_bytes())
 def test_final_tag(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); (p/'src').mkdir(); k=b'x'*32; foldervault.seal(p/'src',p/'enc',k)
   b=bytearray((p/'enc').read_bytes()); b[-1]^=1; (p/'enc').write_bytes(b)
   from cryptography.exceptions import InvalidTag
   with self.assertRaises(InvalidTag): foldervault.unlock(p/'enc',p/'out',k)
   self.assertFalse((p/'out').exists()); self.assertEqual(set(x.name for x in p.iterdir()),{'src','enc'})
