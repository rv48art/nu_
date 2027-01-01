import unittest,constants,language5,test06
class CompactConstants(unittest.TestCase):
 def test_roundtrip(self):
  for s in ['print(0)\nprint(-127)\nprint(9223372036854775807)','print("你好")\nprint(1.25)','a=[1,2,3]\nprint(a[1])']:
   raw=language5.compile(s);self.assertEqual(constants.unpack(constants.pack(raw)),raw)
 def test_native(self):
  raw=language5.compile('print(123)');r=test06.Native().run_raw(constants.unpack(constants.pack(raw)));self.assertEqual(r.stdout.strip(),'123')
 def test_bad(self):
  for b in [b'VM6\1\0\x80',b'VM6\1\0'+b'\xff'*10,b'VM6\1\2']:
   with self.assertRaises(ValueError): constants.unpack(b)
