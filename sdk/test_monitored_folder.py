import tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import foldervault as f, managed_vault as m
class FolderMonitor(unittest.TestCase):
 def test_roundtrip_and_abort(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); s=p/'source'; s.mkdir(); (s/'a').write_bytes(b'x'*2000000); k=b'x'*32
   g=Mock(); f.seal(s,p/'vault',k,guard=g); n=g.call_count
   for stop in (2, n):
    with self.assertRaises(ValueError): f.seal(s,p/'failed',k,guard=Mock(side_effect=[None]*(stop-1)+[ValueError('removed')]))
    self.assertFalse((p/'failed').exists())
   g.reset_mock(); f.unlock(p/'vault',p/'out',k,guard=g); n=g.call_count
   self.assertEqual((p/'out'/'a').read_bytes(),(s/'a').read_bytes())
   for stop in (2,n-2,n):
    with self.assertRaises(ValueError): f.unlock(p/'vault',p/'failed',k,guard=Mock(side_effect=[None]*(stop-1)+[ValueError('removed')]))
    self.assertFalse((p/'failed').exists())
   self.assertEqual({x.name for x in p.iterdir()},{'source','vault','out'})
 def test_managed_folder(self):
  with patch('managed_vault.require_volume'),patch('managed_vault.read_credential',return_value=b'b'),patch('managed_vault.unwrap',return_value=b'k'*32),patch('managed_vault.locked'),patch('managed_vault.checked') as reg,patch('managed_vault.fingerprint',return_value='id'),patch('foldervault.seal') as seal:
   reg.return_value.entries={'id':'active'}
   m.operate_monitored('/m','pw','reg',b's'*32,'digest','src','dst',expected_uuid='12345678-1234-4321-8765-123456789abc',folder=True)
   self.assertTrue(callable(seal.call_args.kwargs['guard']))
