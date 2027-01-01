import tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import vault, managed_vault
class Monitor(unittest.TestCase):
 def test_abort(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'a',Path(d)/'b'; a.write_bytes(b'x'*(vault.CHUNK+1))
   guard=Mock(side_effect=[None,None,ValueError('removed')])
   with self.assertRaisesRegex(ValueError,'removed'): vault.transform(a,b,b'k'*32,guard=guard)
   self.assertEqual(list(Path(d).iterdir()),[a])
 def test_final_abort(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'a',Path(d)/'b'; a.write_bytes(b'')
   with self.assertRaises(ValueError): vault.transform(a,b,b'k'*32,guard=Mock(side_effect=[None,ValueError('removed')]))
   self.assertFalse(b.exists())
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   a,b,c=[Path(d)/x for x in 'abc']; a.write_bytes(b'x'*(vault.CHUNK+1)); g=Mock()
   vault.transform(a,b,b'k'*32,guard=g); vault.transform(b,c,b'k'*32,True,guard=g)
   self.assertEqual(a.read_bytes(),c.read_bytes()); self.assertEqual(g.call_count,8)
 def test_managed(self):
  with patch('managed_vault.require_volume') as check, patch('managed_vault.read_credential',return_value=b'blob'), patch('managed_vault.unwrap',return_value=b'k'*32), patch('managed_vault.locked'), patch('managed_vault.checked') as reg, patch('managed_vault.fingerprint',return_value='id'), patch('managed_vault.transform') as transform:
   reg.return_value.entries={'id':'active'}
   managed_vault.operate_monitored('/mount','pw','reg',b's'*32,'digest','src','dst',expected_uuid='12345678-1234-4321-8765-123456789abc')
   transform.call_args.kwargs['guard'](); self.assertEqual(check.call_count,2)
