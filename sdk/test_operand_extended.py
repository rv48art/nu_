import unittest,random
from operand_extended import encode,decode
class TestExtended(unittest.TestCase):
 def test_roundtrip(self):
  r=random.Random(48)
  for a in ([],[0]*100,[-2**31,2**31-1], [123456789]*100,[-123456789,123456789]*100,[r.randint(-2**31,2**31-1) for _ in range(1000)]): self.assertEqual(decode(encode(a)),a)
 def test_repeat(self): self.assertEqual(encode([123456789]*100)[0],1)
 def test_dictionary(self): self.assertEqual(encode([-123456789,123456789]*100)[0],2)
 def test_invalid(self):
  for a in ([True],[2**31],[-2**31-1],[0]*65537):
   with self.assertRaises(ValueError): encode(a)
 def test_malformed(self):
  for a in (b'',b'\x03',b'\x01\x00\x00',b'\x01\x01\x00',b'\x02\xff'):
   with self.assertRaises(ValueError): decode(a)
