import unittest
from unittest.mock import Mock
from bridge_permissions import Bridge,Grant
class RevocationTests(unittest.TestCase):
    def setUp(self):
        self.a=Grant('/a','/b'); self.b=Grant('/c','/d'); self.op=Mock(); self.bridge=Bridge(self.op,[self.a,self.b])
    def test_selective(self):
        self.bridge.revoke(self.a)
        with self.assertRaises(PermissionError): self.bridge.dispatch(vars(self.a))
        self.bridge.dispatch(vars(self.b)); self.op.assert_called_once()
    def test_all(self):
        self.bridge.revoke_all()
        for g in (self.a,self.b):
            with self.assertRaises(PermissionError): self.bridge.dispatch(vars(g))
        self.op.assert_not_called()
    def test_idempotent(self):
        self.bridge.revoke(self.a); self.bridge.revoke(self.a)
        with self.assertRaises(PermissionError): self.bridge.dispatch(vars(self.a))
    def test_no_remote_revoke(self):
        with self.assertRaises(ValueError): self.bridge.dispatch({'operation':'revoke_all'})
        self.bridge.dispatch(vars(self.a))
