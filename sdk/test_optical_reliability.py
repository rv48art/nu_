import unittest
from PIL import Image
import artistic
from patternkey import wrap,unwrap
class Reliability(unittest.TestCase):
    def test_arbitrary_rotation(self):
        key=bytes(range(32)); password='test password only'; blob=wrap(key,password)
        for angle in (13.5,47.25,123.75,271.5):
            with self.subTest(angle=angle):
                result=artistic.scan(artistic.render(blob).rotate(angle,resample=Image.Resampling.BILINEAR))
                self.assertEqual(result,blob)
        self.assertEqual(unwrap(result,password),key)
