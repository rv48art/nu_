# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only network probes retry within the Guard UI deadline."""
import subprocess
import unittest
from unittest.mock import patch
import windows_security as provider
import vpn_status

class NetworkProbe(unittest.TestCase):
    def setUp(self):
        self.ok=dict(wgUp=False,wgService=False,nativeUp=False,Public=True,Private=True,Domain=True)

    def test_completed_sample_returns_immediately(self):
        with patch.object(provider,'_network_sample',return_value=self.ok) as probe:
            self.assertEqual(self.ok,provider.network())
            self.assertEqual(probe.call_count,1)

    def test_timeout_and_partial_retry(self):
        for first in (subprocess.TimeoutExpired('provider',9),{},dict(wgUp=False),dict(self.ok,wgUp=True)):
            with self.subTest(probe=type(first)):
                with patch.object(provider,'_network_sample',side_effect=[first,self.ok]) as probe:
                    self.assertEqual(self.ok,provider.network())
                    self.assertEqual(probe.call_count,2)

    def test_incomplete_samples_never_imply_disconnected(self):
        with patch.object(provider,'_network_sample',side_effect=[dict(wgUp=False),dict(wgService=False,nativeUp=False)]):
            self.assertEqual(vpn_status.UNKNOWN,vpn_status.describe(provider.network(),True))

    def test_failure_retains_only_observed_data(self):
        with patch.object(provider,'_network_sample',side_effect=[dict(wgUp=True),OSError()]):
            self.assertEqual({'wgUp':True},provider.network())
        with patch.object(provider,'_network_sample',side_effect=[OSError(),ValueError()]):
            self.assertEqual({},provider.network())
