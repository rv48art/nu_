import unittest
import nu_language as n
import directlex as d
import compound_commands as cc
import constants
import language5
from pathlib import Path

class Compatibility(unittest.TestCase):
    def test_examples(self):
        for name, result in [('Signal', [49,8]), ('Orbit',[5,4,3,2,1]), ('Vector',[32]), ('Pulse',[9]*32)]:
            p = Path(__file__).parent.parent / 'studio' / 'Programs' / (name+'.nu')
            raw = n.compile_text(p.read_text())
            blob = n.optimized(raw)
            self.assertLessEqual(len(blob),len(n.minimize(raw)))
            self.assertEqual(n.execute(blob),result)
            self.assertEqual(list(map(float,n.execute(blob, True))),result)

    def test_sdk_v7(self):
        h = d.sdk_digest()
        raw = cc.assemble_fused(dict(version=7,dictionary=h,compound_version=2,
             compound_dictionary=cc.fused_digest(h),constants=[7],
             code=[[1,0],['arc:relu-square'],[11],[0]]))
        self.assertEqual(language5.run(constants.unpack(raw)),[49.0])
        self.assertNotEqual(h, d.digest(7))

    def test_bad_pair_dictionary(self):
        with self.assertRaises(ValueError):
            cc.assemble_fused(dict(version=7,dictionary=d.sdk_digest(),compound_version=2,
                                compound_dictionary=cc.fused_digest(),constants=[],code=[[0]]))
