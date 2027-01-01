import unittest,tempfile,os
from pathlib import Path
import recovery_stage as r
class RecoveryStageTests(unittest.TestCase):
    def test_active(self):
        with tempfile.TemporaryDirectory() as p:
            with r.staging(p) as stage:
                with self.assertRaises(BlockingIOError): r.cleanup(p)
                self.assertTrue(Path(stage).exists())
            self.assertEqual(os.listdir(p),[])
    def test_orphan(self):
        with tempfile.TemporaryDirectory() as p:
            d=Path(p)/(r.PREFIX+'orphan'); d.mkdir(mode=0o700); (d/'data').write_text('test')
            other=Path(p)/'other'; other.mkdir()
            (Path(p)/(r.PREFIX+'link')).symlink_to(other)
            self.assertEqual(r.cleanup(p),[d.name]); self.assertTrue(other.exists())
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as p:
            d=Path(p)/(r.PREFIX+'unsafe'); d.mkdir(mode=0o755)
            self.assertEqual(r.cleanup(p),[])
