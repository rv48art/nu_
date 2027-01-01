import unittest, secrets
import credentials, patternkey
class CredentialTests(unittest.TestCase):
    def test_lifecycle(self):
        key=secrets.token_bytes(32); r=credentials.Registry(key)
        a=patternkey.wrap(key,'primary password'); b=patternkey.wrap(key,'backup password')
        i=r.enroll(a,'primary password')
        with self.assertRaises(ValueError): r.revoke(i)
        r.enroll(b,'backup password'); r.revoke(i)
        with self.assertRaises(ValueError): r.unlock(a,'primary password')
        self.assertEqual(r.unlock(b,'backup password'),key)
        with self.assertRaises(ValueError): r.enroll(a,'primary password')
        self.assertEqual(patternkey.unwrap(a,'primary password'),key)
    def test_foreign(self):
        r=credentials.Registry(secrets.token_bytes(32)); a=patternkey.wrap(secrets.token_bytes(32),'foreign password')
        with self.assertRaises(ValueError): r.enroll(a,'foreign password')
        with self.assertRaises(ValueError): r.unlock(a,'foreign password')
