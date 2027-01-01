"""Check routing and Defender state handling without changing the host."""
import sys
import unittest
from unittest.mock import patch, Mock
import windows_host as host


class WindowsTests(unittest.TestCase):
    def test_defender_status_must_be_explicit(self):
        data = dict.fromkeys(host.DEFENDER_FLAGS, True)
        data.update(DefenderSignaturesOutOfDate=False, AntivirusSignatureVersion='1.2.3')
        self.assertTrue(host.guard_values(data)[0])
        for key in (*host.DEFENDER_FLAGS, 'DefenderSignaturesOutOfDate', 'AntivirusSignatureVersion'):
            item = data.copy()
            del item[key]
            if key == 'AMServiceEnabled':
                with self.assertRaises(ValueError):
                    host.guard_values(item)
            else:
                self.assertFalse(host.guard_values(item)[0], key)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows routes')
    def test_host_routing(self):
        import actions
        parent = Mock()
        with patch('os.startfile') as start:
            actions.launch(parent, 'Music & video')
            parent.open_oidar.assert_called_once_with()
            start.assert_not_called()
            for name in ('Symbol guide', 'Display', 'Settings', 'Updates', 'Windows Security'):
                actions.launch(parent, name)
                start.assert_called_with(host.TARGETS[name])
