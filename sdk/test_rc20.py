import unittest, random, struct, language5, test06
class Standard(unittest.TestCase):
 def test_invalid_operands(self):
  for b in [b'VM5\x80\x00\x00',b'VM5\x00\x02\x80\x20\x00',b'VM5\x00\x10\x81\x20\x00',b'VM5\x01\x00'+struct.pack('<q',-2**63)+b'\x00',b'VM5\x00'+b'\x00'*100001]:
   self.assertEqual(test06.Native().run_raw(b).returncode,1)
   with self.assertRaises(ValueError): language5.run(b)
 def test_random_native_inputs(self):
  r=random.Random(2026)
  for _ in range(200):
   b=b'VM5'+r.randbytes(r.randrange(0,128))
   self.assertIn(test06.Native().run_raw(b).returncode,(0,1))
