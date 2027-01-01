import unittest
from PIL import Image, ImageDraw
import artistic
class ArtisticTests(unittest.TestCase):
    def setUp(self): self.blob=b'HPK1'+bytes(range(76))
    def test_roundtrip(self):
        im=artistic.render(self.blob)
        self.assertEqual(artistic.scan(im.rotate(90)),self.blob)
    def test_damage(self):
        im=artistic.render(self.blob); d=ImageDraw.Draw(im)
        for x,y in list(artistic.points())[:704]: d.rectangle((x-2,y-2,x+2,y+2),fill=0)
        self.assertEqual(artistic.scan(im),self.blob)
    def test_blank(self):
        with self.assertRaises(ValueError): artistic.scan(Image.new('L',(1024,1024)))
