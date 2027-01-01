import unittest
from unittest.mock import Mock
from recovery_verify import verify
class VerifyTests(unittest.TestCase):
    def test_match(self):
        self.assertTrue(verify(Mock(load=Mock(return_value=b'a'*32)),Mock(load=Mock(return_value=b'a'*32))))
    def test_mismatch(self):
        with self.assertRaises(ValueError): verify(Mock(load=Mock(return_value=b'a'*32)),Mock(load=Mock(return_value=b'b'*32)))
    def test_invalid(self):
        with self.assertRaises(ValueError): verify(Mock(load=Mock(return_value=b'a')),Mock(load=Mock(return_value=b'a')))
    def test_no_fallback(self):
        emergency=Mock()
        with self.assertRaises(RuntimeError): verify(Mock(load=Mock(side_effect=RuntimeError('unavailable'))),emergency)
        emergency.load.assert_not_called()
