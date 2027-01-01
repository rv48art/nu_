import unittest
from unittest.mock import patch,MagicMock
import numpy as np
import camerascan,artworkscan
from patternkey import wrap,unwrap
class CameraScan(unittest.TestCase):
    def test_frames(self):
        key=bytes(range(32)); password='test password only'
        frame=np.asarray(artworkscan.marker(wrap(key,password)))
        self.assertEqual(unwrap(camerascan.scan_frames([np.zeros((400,400),dtype=np.uint8),frame]),password),key)
    def test_budget(self):
        with self.assertRaises(ValueError): camerascan.scan_frames([None,None],max_frames=1)
    def test_release(self):
        cap=MagicMock(); cap.isOpened.return_value=False
        with patch('camerascan.cv2.VideoCapture',return_value=cap):
            with self.assertRaises(RuntimeError): camerascan.scan_camera()
        cap.release.assert_called_once()
