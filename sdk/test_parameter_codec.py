import unittest, random
import parameter_codec as p
class TestParameters(unittest.TestCase):
    def test_defaults(self):
        d=list(range(100)); self.assertEqual(p.encode(d,d),b'\x02'); self.assertEqual(p.decode(b'\x02',d),d)
    def test_sparse(self):
        d=list(range(100)); v=d[:]; v[50]=-9; b=p.encode(v,d); self.assertEqual(b[0],1); self.assertEqual(p.decode(b,d),v)
    def test_dense(self):
        d=[0]*100; v=[9]*100; b=p.encode(v,d); self.assertEqual(b[0],0); self.assertEqual(p.decode(b,d),v)
    def test_invalid(self):
        for b in (b'',b'\x03',b'\x02x',b'\x01\x80',b'\x01'):
            with self.assertRaises(ValueError): p.decode(b,[0])
    def test_arity(self):
        with self.assertRaises(ValueError): p.encode([1],[])
    def test_random(self):
        r=random.Random(78)
        for n in range(100):
            d=[r.randrange(-100,100) for _ in range(n)]; v=[x if r.random()<.8 else r.randrange(-100,100) for x in d]; self.assertEqual(p.decode(p.encode(v,d),d),v)
