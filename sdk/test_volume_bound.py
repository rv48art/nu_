import unittest
from unittest.mock import patch, MagicMock
from managed_vault import operate_bound
U='12345678-1234-4321-8765-123456789abc'
class Bound(unittest.TestCase):
 def run_op(self, **kw):
  return operate_bound('/mount','pw','registry',b's'*32,'digest','src','dst',expected_uuid=kw.pop('expected_uuid',U),**kw)
 def test_invalid_uuid(self):
  with patch('managed_vault.read_credential') as read:
   with self.assertRaises((ValueError,TypeError,AttributeError)): self.run_op(expected_uuid=None)
   read.assert_not_called()
 def test_wrong_volume(self):
  with patch('managed_vault.require_volume',side_effect=ValueError('wrong')), patch('managed_vault.read_credential') as read:
   with self.assertRaises(ValueError): self.run_op()
   read.assert_not_called()
 def test_recheck(self):
  with patch('managed_vault.require_volume',side_effect=[None,ValueError('changed')]) as check, patch('managed_vault.read_credential',return_value=b'blob'), patch('managed_vault.unwrap',return_value=b'k'*32), patch('managed_vault.locked'), patch('managed_vault.checked') as reg, patch('managed_vault.fingerprint',return_value='id'), patch('managed_vault.transform') as transform:
   reg.return_value.entries={'id':'active'}
   with self.assertRaisesRegex(ValueError,'changed'): self.run_op()
   self.assertEqual(check.call_count,2); transform.assert_not_called()
 def test_success(self):
  with patch('managed_vault.require_volume') as check, patch('managed_vault.read_credential',return_value=b'blob'), patch('managed_vault.unwrap',return_value=b'k'*32), patch('managed_vault.locked'), patch('managed_vault.checked') as reg, patch('managed_vault.fingerprint',return_value='id'), patch('managed_vault.transform') as transform, patch('managed_vault.foldervault.unlock') as folder:
   reg.return_value.entries={'id':'active'}
   self.run_op(); transform.assert_called_once(); self.run_op(folder=True,decrypt=True); folder.assert_called_once(); self.assertEqual(check.call_count,4)
