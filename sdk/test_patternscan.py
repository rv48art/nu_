import tempfile, unittest
from pathlib import Path
from PIL import Image, ImageEnhance
from patternkey import image_key, wrap, unwrap
from patternscan import scan

class ScanTests(unittest.TestCase):
    def test_transforms(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'key.png'; blob=wrap(b'x'*32,'test password 123'); image_key(blob,p)
            self.assertEqual(scan(p),blob)
            with Image.open(p) as im:
                for angle in (0,90,180,270):
                    q=Path(d)/'photo.jpg'; ImageEnhance.Brightness(im.rotate(angle).resize((672,672))).enhance(.8).save(q,quality=65)
                    self.assertEqual(scan(q),blob)
            self.assertEqual(unwrap(scan(q),'test password 123'),b'x'*32)
    def test_reject(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'blank.png'; Image.new('L',(336,336),255).save(p)
            with self.assertRaises(ValueError): scan(p)
            Image.new('L',(336,500),255).save(p)
            with self.assertRaises(ValueError): scan(p)
