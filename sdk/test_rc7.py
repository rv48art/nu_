import unittest, secure, language5, constants, test06, struct, zlib
class RC7(unittest.TestCase):
 def test_direct_container(self):
  raw=constants.pack(language5.compile('print(42)'))
  for b in [secure.pack(raw,1),b'HDD3\1\0'+struct.pack('<I',len(raw))+raw,b'HDD3\1\1'+struct.pack('<I',len(raw))+zlib.compress(raw)]:
   r=test06.Native().run_raw(b);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout,'42\n')
 def test_reject_protected_and_data(self):
  raw=language5.compile('print(42)')
  for b in [secure.pack(raw,0),secure.pack(raw,1,'password'),secure.pack(raw,1,'password',True)]:self.assertNotEqual(test06.Native().run_raw(b).returncode,0)
 def test_malformed(self):
  raw=language5.compile('print(42)'); h=b'HDD3\1\1'+struct.pack('<I',len(raw)); c=zlib.compress(raw)
  for b in [h+c+b'x',h+c[:-1],b'HDD3\1\1'+struct.pack('<I',1)+c,b'HDD3\1\0'+struct.pack('<I',len(raw)+1)+raw]:self.assertNotEqual(test06.Native().run_raw(b).returncode,0)
