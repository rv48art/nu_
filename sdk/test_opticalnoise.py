import unittest
import numpy as np
from PIL import Image
import artistic,opticalnoise,camerascan
from patternkey import wrap,unwrap

class NoiseTests(unittest.TestCase):
    def test_gradient(self):
        key=bytes(range(32)); password='test password only'; blob=wrap(key,password)
        dots=np.asarray(artistic.render(blob),dtype=float)/255
        y,x=np.indices(dots.shape)
        background=30+130*x/1024+15*np.sin(y/30)
        image=np.clip(background+90*dots,0,255).astype('uint8')
        self.assertEqual(unwrap(opticalnoise.scan(Image.fromarray(image)),password),key)
    def test_camera_texture(self):
        blob=b'HPK1'+bytes(range(76)); dots=np.asarray(artistic.render(blob),dtype=float)/255
        y,x=np.indices(dots.shape)
        bg=90+35*np.sin(x/35)+35*np.cos(y/45)
        noise=np.random.default_rng(42).normal(0,2,dots.shape)
        frame=np.clip(bg+100*dots+noise,0,255).astype('uint8')
        self.assertEqual(camerascan.scan_frames([frame]),blob)
    def test_blank(self):
        with self.assertRaises(ValueError): opticalnoise.scan(Image.new('L',(1024,1024),100))
