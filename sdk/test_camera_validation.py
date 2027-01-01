import unittest
from unittest.mock import patch
import numpy as np
import camerascan
class CameraValidation(unittest.TestCase):
    def test_invalid_frames_skipped(self):
        valid=np.zeros((32,32),dtype=np.uint8)
        frames=[None, [], np.zeros((0,32),dtype=np.uint8), np.zeros((32,32,2),dtype=np.uint8), np.zeros((32,32),dtype=np.float32), valid]
        with patch('camerascan.scan_image',return_value=b'credential') as scan:
            self.assertEqual(camerascan.scan_frames(frames),b'credential')
            self.assertEqual(scan.call_count,1)
    def test_no_extra_frame_consumed(self):
        def frames():
            yield None
            raise AssertionError('read beyond frame budget')
        with self.assertRaises(ValueError): camerascan.scan_frames(frames(),max_frames=1)
    def test_invalid_limits(self):
        for n,t in [(True,1),(1.5,1),(1,float('nan')),(1,float('inf'))]:
            with self.assertRaises(ValueError): camerascan.scan_frames([],n,t)
