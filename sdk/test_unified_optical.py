import unittest
import numpy as np
from PIL import Image
import artistic, camerascan
from patternkey import wrap, unwrap

class UnifiedOptical(unittest.TestCase):
    def test_frameless_camera(self):
        key=bytes(range(32)); password='test password only'
        image=Image.new('L',(1400,1300)); image.paste(artistic.render(wrap(key,password)).rotate(90),(120,200))
        frame=np.asarray(image)
        self.assertEqual(unwrap(camerascan.scan_frames([frame]),password),key)
    def test_blank(self):
        with self.assertRaises(ValueError): camerascan.scan_frames([np.zeros((1024,1024),dtype=np.uint8)])
