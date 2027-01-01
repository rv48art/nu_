import unittest
import cv2
import numpy as np
from PIL import Image
from patternkey import wrap,unwrap
import artworkscan
class ArtworkScan(unittest.TestCase):
    def test_perspective(self):
        key=bytes(range(32)); password='test password only'; blob=wrap(key,password)
        src=np.asarray(artworkscan.marker(blob)); p=np.float32([[0,0],[1103,0],[1103,1103],[0,1103]])
        q=np.float32([[200,120],[1350,190],[1260,1320],[130,1190]])
        canvas=cv2.warpPerspective(src,cv2.getPerspectiveTransform(p,q),(1500,1450))
        self.assertEqual(unwrap(artworkscan.scan(Image.fromarray(canvas)),password),key)
    def test_blank(self):
        with self.assertRaises(ValueError): artworkscan.scan(Image.new('L',(1200,1200)))
