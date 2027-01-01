# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline tests. No real VPN profiles, adapters or antivirus settings are used."""
from pathlib import Path
import tempfile
import unittest
import sys
import os

import windows_host as host
import vpn_status as vpn


class ProviderTests(unittest.TestCase):
    def sample(self):
        return dict(health=dict(av=0, firewall=0, updates=0),
                    products=[dict(name='Sample AV',state=0,signatures=1),
                              dict(name='Defender',state=1,signatures=0)],
                    network=dict(Public=True,Domain=True,Private=True))

    def test_active_vendor(self):
        data=self.sample()
        title,rows=host.system_checks(data,'On')
        self.assertTrue(all(ok for _,ok,_ in rows))
        self.assertEqual(len(rows),9)
        self.assertEqual(rows[1][2],'Sample AV')
        self.assertNotIn('Defender',title)

    def test_incomplete_or_stale_never_pass(self):
        for state in (1,2,3):
            data=self.sample()
            data['products'][0]['state']=state
            self.assertFalse(host.protection(data)[0])
        for sig in (0,-1,None,True,'1'):
            data=self.sample()
            data['products'][0]['signatures']=sig
            self.assertFalse(host.protection(data)[0])
        for health in (1,2,3,None,False,'0'):
            data=self.sample()
            data['health']['av']=health
            self.assertFalse(host.protection(data)[0])
        self.assertFalse(host.protection({})[0])
        data=self.sample()
        data['products'][1]['state']=0
        self.assertFalse(host.protection(data)[0])

    def test_inconsistent_profile_is_visible(self):
        data=self.sample()
        data['network']['Public']=False
        title,rows=host.system_checks(data,'On')
        self.assertIn('Review',title)
        self.assertEqual([name for name,ok,_ in rows if not ok],['Public default'])
        self.assertFalse(host.system_checks(self.sample(),'Unknown')[1][0][1])
        for dat in (None, [], {'products':'wrong'}, {'products':[{'state':False}]},
                    {'products':[dict(state=0,name='<spoof>',signatures=1)]}):
            with self.assertRaises(ValueError):
                host.protection(dat)


class VpnTests(unittest.TestCase):
    def test_unknown_does_not_imply_connected(self):
        for win in (True,False):
            for data in ({}, None, {'vpn':'true'}, {'wgUp':1}):
                self.assertEqual(vpn.describe(data,win),vpn.UNKNOWN)
        self.assertIn('Check adapter',vpn.describe(dict(wgService=True),True))
        self.assertIn('Check service',vpn.describe(dict(wgUp=True),True))
        self.assertIn('disconnected',vpn.describe(dict(wgUp=False,wgService=False,nativeUp=False),True))
        self.assertIn('VPN connected',vpn.describe(dict(nativeUp=True),True))
        self.assertIn('split',vpn.describe(dict(wgUp=True,wgService=True,v4=True,v6=False),True))
        self.assertIn('Check routes',vpn.describe(dict(wgUp=True,wgService=True),True))

    def test_network_manager(self):
        data=dict(wireguard=False,vpn=False,profile=True)
        self.assertIn('Disconnected',vpn.describe(data,False))
        self.assertIn('changing',vpn.describe(dict(data,transition=True),False))
        self.assertIn('Check handshake',vpn.describe(dict(data,wireguard=True),False))
        self.assertIn('VPN active',vpn.describe(dict(data,vpn=True),False))

    @unittest.skipUnless(sys.platform.startswith('linux'),'Linux provider file handling')
    def test_reject_unsafe_file_input(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'profile.conf'
            valid=b'[Interface]\n[Peer]\n'
            for body in [b'',b'no sections',valid+b'PostUp = ignored',valid+b'\n preDown=ignored',
                         valid+b'\x00',valid+b'#'*131073]:
                f.write_bytes(body)
                f.chmod(0o600)
                with self.assertRaises(ValueError):vpn.provider_file(f)
            f.write_bytes(valid)
            self.assertEqual(vpn.provider_file(f),valid)
            f.chmod(0o666)
            with self.assertRaises(ValueError):vpn.provider_file(f)
            alias=f.parent/'link.conf'
            alias.symlink_to(f)
            with self.assertRaises(OSError):vpn.provider_file(alias)
            alias.unlink()
            os.mkfifo(alias)
            with self.assertRaises(ValueError):vpn.provider_file(alias)


if __name__=='__main__':
    unittest.main()
