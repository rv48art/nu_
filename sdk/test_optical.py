import tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw
import cv2, numpy as np
import optical
from patternkey import wrap,unwrap

class OpticalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.key=bytes(range(32)); cls.blob=wrap(cls.key,'test password only')
    def test_artwork_and_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'art.png'; Image.new('RGB',(1000,900),'#9d283c').save(p)
            im=optical.render(self.blob,p); im.rotate(90,expand=True).save(p)
            self.assertEqual(unwrap(optical.scan(p),'test password only'),self.key)
    def test_perspective_and_damage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'photo.jpg'; im=optical.render(self.blob); w,h=im.size
            ImageDraw.Draw(im).rectangle((w//2,h//2,w//2+15,h//2+15),fill='white')
            mat=cv2.getPerspectiveTransform(np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]),np.float32([[25,15],[w+5,35],[w-10,h+20],[10,h-5]]))
            out=cv2.warpPerspective(np.asarray(im),mat,(w+40,h+40),borderValue=(255,255,255)); Image.fromarray(out).save(p,quality=85)
            self.assertEqual(optical.scan(p),self.blob)
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'blank.png'; Image.new('RGB',(500,500),'white').save(p)
            with self.assertRaises(ValueError): optical.scan(p)
        with self.assertRaises(ValueError): optical.parse(optical.payload(self.blob)[:-4]+'AA==')
