import unittest
from decimal import Decimal as D
from operand_decimal import encode,decode
class DecimalTests(unittest.TestCase):
    def test_roundtrip(self):
        v=list(map(D,['1.2300','-0.00','0','-123.4','1E+100','2147483647']))
        self.assertEqual([x.as_tuple() for x in v],[x.as_tuple() for x in decode(encode(v))])
    def test_empty(self): self.assertEqual(decode(encode([])),[])
    def test_repeat(self): self.assertLess(len(encode([D('123.45')]*100)),30)
    def test_invalid(self):
        for v in [D('NaN'),D('Infinity'),D('2147483648'),D('1E+1000001'),1.2]:
            with self.assertRaises(ValueError): encode([v])
    def test_trailing(self):
        with self.assertRaises(ValueError): decode(encode([D('1')])+b'x')
