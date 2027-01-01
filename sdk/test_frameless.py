import unittest
from PIL import Image
import artistic,frameless
from patternkey import wrap,unwrap
class FramelessTests(unittest.TestCase):
    def test_offset(self):
        key=bytes(range(32)); password='test password only'; blob=wrap(key,password)
        im=Image.new('L',(1500,1300)); im.paste(artistic.render(blob),(300,90))
        self.assertEqual(unwrap(frameless.scan(im),password),key)
    def test_rotated(self):
        blob=b'HPK1'+bytes(range(76)); im=Image.new('L',(1400,1300)); im.paste(artistic.render(blob).rotate(90),(120,200))
        self.assertEqual(frameless.scan(im),blob)
    def test_blank(self):
        with self.assertRaises(ValueError): frameless.scan(Image.new('L',(1200,1200)))
