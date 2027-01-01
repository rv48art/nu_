"""Exercise diagnostics and file handling without modifying system state."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import documents
import system_info
import verify


class LocalChecks(unittest.TestCase):
    def test_complete_symbol_catalogue(self):
        symbols=Path(__file__).resolve().parents[1]/'sdk'/'symbols'
        entries=json.loads((symbols/'catalog.json').read_text())
        self.assertEqual(len(entries),84)
        self.assertEqual(len({e['id'] for e in entries}),59)
        self.assertEqual(len({e['name'] for e in entries}),84)
        self.assertEqual(len({e['file'] for e in entries}),84)
        for e in entries:
            self.assertEqual(e['codepoint'],f"U+{0xE000+e['id']:04X}")
            self.assertTrue((symbols/e['file']).is_file())

    def test_profile_order(self):
        data={'nftables':[{'chain':{'hook':a,'policy':b}} for a,b in (
            ('output','accept'),('input','drop'),('forward','drop'))]}
        with patch.object(verify,'call',return_value=json.dumps(data)):
            self.assertTrue(verify.policies())
        data['nftables'][1]['chain']['policy']='accept'
        with patch.object(verify,'call',return_value=json.dumps(data)):
            self.assertFalse(verify.policies())

    def test_missing_policy_is_not_success(self):
        with patch.object(verify,'call',return_value='{"nftables":[]}'):
            self.assertFalse(verify.policies())

    @patch.object(system_info,'LIVE',True)
    def test_live_overlay(self):
        self.assertEqual(system_info.filesystem(),'Temporary overlay')

    @patch.object(system_info,'LIVE',False)
    def test_encrypted_root(self):
        with patch.object(system_info,'output',side_effect=['ext4','/dev/mapper/linux','crypt ext4\npart crypto_LUKS\ndisk']):
            self.assertEqual(system_info.filesystem(),'ext4 · LUKS')

    @patch.object(system_info,'LIVE',False)
    def test_plain_root(self):
        with patch.object(system_info,'output',side_effect=['ext4','/dev/vda2','part ext4\ndisk']):
            self.assertEqual(system_info.filesystem(),'ext4')

    @patch.object(system_info.Path,'is_dir',return_value=False)
    def test_bios(self,_):
        self.assertEqual(system_info.secure_boot(),'Legacy BIOS')

    @patch.object(system_info.Path,'is_dir',return_value=True)
    @patch.object(system_info.Path,'glob',side_effect=lambda *a,**kw:iter(()))
    def test_efi_inconclusive(self,*_):
        with patch.object(system_info,'output',return_value='Unavailable'):
            self.assertEqual(system_info.secure_boot(),'UEFI · Unknown')

    @patch.object(system_info.Path,'is_dir',return_value=True)
    @patch.object(system_info.Path,'glob',side_effect=lambda *a,**kw:iter(()))
    def test_firmware_results(self,*_):
        for text,expected in [('SecureBoot enabled','On'),('SecureBoot disabled','Off'),
                               ("This system doesn't support Secure Boot",'UEFI · Unsupported')]:
            with patch.object(system_info,'output',return_value=text):
                self.assertEqual(system_info.secure_boot(),expected)


class Files(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/'test.nu'

    def test_read_limit(self):
        self.path.write_bytes(b'1234')
        with self.assertRaises(ValueError):
            documents.read_source(self.path,3)
        self.assertEqual(documents.read_source(self.path,4),'1234')

    def test_source_bom(self):
        self.path.write_bytes('push 2'.encode('utf-8-sig'))
        self.assertEqual(documents.read_source(self.path,20),'push 2')

    def test_document_atomic_replace(self):
        self.path.write_text('old')
        documents.replace_document(self.path,b'new')
        self.assertEqual(self.path.read_bytes(),b'new')
        if os.name=='posix':
            self.assertEqual(self.path.stat().st_mode & 0o077,0)

    def test_failure_retains_original(self):
        self.path.write_text('old')
        with patch.object(documents.os,'replace',side_effect=OSError('unavailable')):
            with self.assertRaises(OSError):
                documents.replace_document(self.path,b'new')
        self.assertEqual(self.path.read_text(),'old')
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])

    @unittest.skipUnless(os.name=='posix','Unix symbolic link behavior')
    def test_links_do_not_redirect_writes(self):
        other=self.path.parent/'another.nu'
        other.write_bytes(b'old')
        self.path.symlink_to(other)
        with self.assertRaises(ValueError):
            documents.replace_document(self.path,b'new')
        self.assertEqual(other.read_bytes(),b'old')
