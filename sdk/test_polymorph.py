import unittest, random
import polymorph as p
class TestPolyMorph(unittest.TestCase):
 def test_ids(self):
  for n in (0,127,128,255,256,2**32-1): self.assertEqual(p.decode_id(p.encode_id(n)),n)
 def test_catalog(self):
  rows=p.catalog(); self.assertEqual(len(rows),54); self.assertEqual(len({r['pattern'] for r in rows}),54)
  for r in rows: self.assertEqual(p.decode_id(p.resolve(r['pattern'])),r['id'])
 def test_unknown(self):
  with self.assertRaises(ValueError): p.resolve('unknown')
 def test_roundtrip(self):
  rng=random.Random(48)
  for w in range(33):
   a=[rng.getrandbits(w) for _ in range(101)]; self.assertEqual(p.decode_uints(p.encode_uints(a)),a)
 def test_empty(self): self.assertEqual(p.decode_uints(p.encode_uints([])),[])
 def test_packing(self): self.assertEqual(len(p.encode_uints([1]*100)),15)
 def test_zero(self): self.assertEqual(len(p.encode_uints([0]*100)),2)
 def test_invalid(self):
  for a in ([-1],[True],[2**32]):
   with self.assertRaises(ValueError): p.encode_uints(a)
 def test_bad_stream(self):
  for a in (b'',b'\x01\x22',b'\x01\x00\x01\x00',b'\x02\x02\xff'):
   with self.assertRaises(ValueError): p.decode_uints(a)
