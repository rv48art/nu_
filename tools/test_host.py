"""Standard-library-only build tests. Run python -IB tools/test_host.py."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rebuild as build
from rebuild import ROOT, execute, plan, recipes
EXPECTED=ROOT/'tools/expected'


class Planning(unittest.TestCase):
    def test_build(self):
        for edition,images in [('All',['Open','Hardware']),('Open',['Open']),('Hardware',['Hardware'])]:
            result=plan(edition,7,4300)
            self.assertEqual(result['editions'],images)
            self.assertEqual(result['threads'],6)
            self.assertEqual(result['memory'],4300)

    def test_invalid_steps_are_not_dispatched(self):
        prefix=[4,4352,'verify-inputs','prepare-base','test-language']
        suffix=['package-vm','verify-bundle']
        for steps in [['assemble Open'],['audit Open'],['assemble Open','audit Hardware'],
                      ['assemble Open','audit Open','assemble Open','audit Open'],['unknown'],[]]:
            with patch.object(build,'execute',return_value=prefix+steps+suffix),self.assertRaises(ValueError):
                plan('All',6,4300)
        with patch.object(build,'execute',return_value=[4,4352,'assemble Open','audit Open']+suffix),self.assertRaises(ValueError):
            plan('Open',6,4352)

    def test_mandatory_edition(self):
        with self.assertRaises(ValueError):
            plan('Other',7,4352)

    def test_verified_boot_menus(self):
        for mode,path in [('grub','boot/grub/grub.cfg'),('bios','isolinux/isolinux.cfg')]:
            header=(ROOT/'boot'/path).read_bytes()
            entries=('\n'.join(execute('Boot',loader=mode))+'\n').encode()
            self.assertEqual(header+entries,(EXPECTED/Path(path).name).read_bytes())

    def test_verified_security_files(self):
        for program,name in [('Kernel','70-nu-desktop.conf'),('Firewall','nftables.conf')]:
            self.assertEqual(('\n'.join(execute(program))+'\n').encode(),(EXPECTED/name).read_bytes())

    def test_source_can_be_compiled_without_third_party_packages(self):
        for name in recipes.PROGRAMS:
            self.assertTrue(execute(name))

    def test_distinct_edition_controls(self):
        op=execute('Edition',edition='Open')
        hw=execute('Edition',edition='Hardware')
        self.assertNotEqual(op[0],hw[0])
        self.assertEqual(op[1],hw[1])
        self.assertEqual(op[4:],[s.removesuffix(' non-free-firmware') for s in hw[4:]])


if __name__=='__main__':
    unittest.main(verbosity=2)
