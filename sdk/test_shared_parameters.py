import unittest
from shared_parameters import Registry
class SharedTests(unittest.TestCase):
    def setUp(self): self.r=Registry([(1,1,[4,5]),(1,2,[7,8])])
    def test_roundtrip(self):
        for version in (1,2):
            for values in ([4,5],[-2147483648,2147483647],[7,8]):
                self.assertEqual(self.r.decode(self.r.encode(1,version,values)),(1,version,values))
    def test_mismatch(self):
        with self.assertRaises(ValueError): Registry([(1,1,[9,5])]).decode(self.r.encode(1,1,[4,5]))
    def test_unknown(self):
        with self.assertRaises(ValueError): Registry([]).decode(self.r.encode(1,1,[4,5]))
    def test_duplicate(self):
        with self.assertRaises(ValueError): Registry([(1,1,[]),(1,1,[])])
    def test_copy(self):
        d=[4]; r=Registry([(1,1,d)]); d[0]=8
        self.assertEqual(r.decode(r.encode(1,1,[4])),(1,1,[4]))
    def test_truncation(self):
        b=self.r.encode(1,1,[4,5])
        for i in range(len(b)):
            with self.assertRaises(ValueError): self.r.decode(b[:i])
    def test_identity(self):
        for sid in (0,-1,True,2**32):
            with self.assertRaises(ValueError): Registry([(sid,1,[])])
