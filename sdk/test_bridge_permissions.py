import unittest
from unittest.mock import Mock
from bridge_permissions import Bridge,Grant
class Tests(unittest.TestCase):
    def setUp(self):
        self.op=Mock(); self.g=Grant('/a','/b'); self.b=Bridge(self.op,[self.g]); self.r=dict(source='/a',destination='/b',decrypt=False,folder=False)
    def test_allowed(self):
        self.assertEqual(self.b.dispatch(self.r),{'status':'completed'}); self.op.assert_called_once_with('/a','/b',decrypt=False,folder=False)
    def test_denied(self):
        for k,v in [('source','/c'),('destination','/c'),('decrypt',True),('folder',True)]:
            with self.assertRaises(PermissionError): self.b.dispatch(dict(self.r,**{k:v}))
        self.op.assert_not_called()
    def test_invalid(self):
        for r in [dict(self.r,extra=1),dict(self.r,decrypt=1),dict(self.r,source='/a/../c'),dict(self.r,source='a')]:
            with self.assertRaises(ValueError): self.b.dispatch(r)
        self.op.assert_not_called()
    def test_failure(self):
        self.op.side_effect=PermissionError('locked')
        with self.assertRaises(PermissionError): self.b.dispatch(self.r)
