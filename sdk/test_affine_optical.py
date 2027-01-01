import unittest
import cv2
import numpy as np
from PIL import Image
import artistic,frameless,camerascan
from patternkey import wrap,unwrap

class AffineOptical(unittest.TestCase):
    def test_squashed(self):
        blob=wrap(bytes(range(32)), 'test password only')
        source=np.asarray(artistic.render(blob))
        frame=cv2.warpAffine(source,np.float32([[1,0,180],[0,.8,170]]),(1400,1300))
        self.assertEqual(unwrap(frameless.scan(Image.fromarray(frame)),'test password only'),bytes(range(32)))
    def test_sparse_outer_ring_geometry(self):
        # Reproducible, synthetic dot patterns with gaps in the rim.
        # Neither credentials nor a camera are needed for this geometry test.
        from random import Random
        for seed in (3,10,11):
            with self.subTest(seed=seed):
                blob=b'HPK1'+Random(seed).randbytes(76)
                source=np.asarray(artistic.render(blob))
                frame=cv2.warpAffine(source,np.float32([[1,0,180],[0,.8,170]]),(1400,1300))
                self.assertEqual(frameless.scan(Image.fromarray(frame)),blob)
    def test_camera_squashed(self):
        blob=b'HPK1'+bytes(range(76))
        frame=cv2.warpAffine(np.asarray(artistic.render(blob)),np.float32([[1,0,150],[0,.85,120]]),(1400,1200))
        self.assertEqual(camerascan.scan_frames([frame]),blob)
