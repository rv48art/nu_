import unittest,tempfile,os
from pathlib import Path
import vault,foldervault
class Streaming(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); data=os.urandom(vault.CHUNK+17); key=os.urandom(32)
   vault.seal_writer(p/'enc',key,len(data),lambda w:w.write(data)); vault.transform(p/'enc',p/'out',key,True); self.assertEqual((p/'out').read_bytes(),data)
 def test_short(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)
   with self.assertRaises(ValueError): vault.seal_writer(p/'enc',os.urandom(32),5,lambda w:w.write(b'x'))
   self.assertEqual(list(p.iterdir()),[])
 def test_no_plain_tar(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); (p/'src').mkdir(); (p/'src'/'x').write_bytes(b'hello'); key=os.urandom(32)
   with patch('foldervault.tempfile.TemporaryDirectory',side_effect=AssertionError): foldervault.seal(p/'src',p/'enc',key)
   foldervault.unlock(p/'enc',p/'out',key); self.assertEqual((p/'out'/'x').read_bytes(),b'hello')
