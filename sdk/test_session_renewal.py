import unittest
from unittest.mock import patch, Mock
from contextlib import nullcontext
from session_guard import SessionGate, SessionLocked
from managed_vault import renew_session
class Renewal(unittest.TestCase):
 def test_renewal(self):
  for mode in ('ok','password','revoked','removed'):
   with self.subTest(mode=mode):
    old=SessionGate(lambda:None)
    with patch('managed_vault.require_volume') as v, patch('managed_vault.read_credential',return_value=b'blob'), patch('managed_vault.unwrap',return_value=b'key') as u, patch('managed_vault.locked',return_value=nullcontext()), patch('managed_vault.checked',return_value=Mock(entries={'fp':'revoked' if mode=='revoked' else 'active'})), patch('managed_vault.fingerprint',return_value='fp'):
     if mode=='password': u.side_effect=ValueError('bad password')
     if mode=='removed': v.side_effect=OSError('removed')
     args=(old,'mount','password','registry',b'admin','digest')
     kw=dict(expected_uuid='12345678-1234-1234-1234-123456789abc')
     if mode=='ok':
      fresh=renew_session(*args,**kw); fresh.check(); self.assertIsNot(old,fresh)
     else:
      with self.assertRaises((ValueError,PermissionError,OSError)): renew_session(*args,**kw)
     with self.assertRaises(SessionLocked): old.check()
