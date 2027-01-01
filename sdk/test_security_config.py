import unittest
from unittest.mock import patch, MagicMock
from security_config import SecurityConfig, monitored_session
class ConfigTests(unittest.TestCase):
    def test_defaults(self): self.assertEqual(SecurityConfig.parse('{}'),SecurityConfig())
    def test_invalid(self):
        for raw in ['{"timeout":true}','{"interval":0}','{"events":"off"}','{"x":1}','{"timeout":1,"timeout":2}','{"timeout":NaN}','[]','{"timeout":1,"interval":2}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError): SecurityConfig.parse(raw)
    @patch('security_config.StorageEvents')
    @patch('security_config.SessionMonitor')
    @patch('managed_vault.renew_session')
    def test_lifecycle(self,renew,monitor,events):
        gate=renew.return_value
        with monitored_session(None,'m','p','r','s','d',expected_uuid='u') as active: self.assertIs(active,gate)
        events.assert_called_once_with(gate); gate.lock.assert_called_once(); monitor.return_value.__exit__.assert_called_once()
    @patch('security_config.StorageEvents')
    @patch('security_config.SessionMonitor')
    @patch('managed_vault.renew_session')
    def test_failure(self,renew,monitor,events):
        events.for_volume.side_effect=OSError('unavailable')
        with self.assertRaises(OSError):
            with monitored_session(None,'m','p','r','s','d',expected_uuid='u',config=SecurityConfig(events='targeted')): self.fail()
        renew.return_value.lock.assert_called_once(); monitor.return_value.__exit__.assert_called_once()
