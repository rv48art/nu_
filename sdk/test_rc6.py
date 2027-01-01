import unittest, language5, constants, test06
class RC6(unittest.TestCase):
 def test_direct_vm6(self):
  raw=language5.compile('print(-123456)\nprint(42)\nprint("你好")'); compact=constants.transform(raw)
  r=test06.Native().run_raw(compact); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(r.stdout.splitlines(),['-123456','42','你好'])
 def test_invalid_unicode(self):
  for s in [b'\xc0\x80',b'\xed\xa0\x80',b'\xf4\x90\x80\x80',b'\xe2\x82',b'\x80']:
   self.assertNotEqual(test06.Native().run_raw(b'VM5\x01\x01'+bytes([len(s)])+s+b'\x00').returncode,0)
 def test_invalid_widevar(self):
  for s in [b'\x80\x00',b'\xff'*10,b'\x80'*9+b'\x02']:
   self.assertNotEqual(test06.Native().run_raw(b'VM6\x01\x00'+s+b'\x00').returncode,0)
