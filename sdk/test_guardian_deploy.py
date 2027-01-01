import tempfile, unittest
from pathlib import Path
from unittest.mock import Mock
from guardian_deploy import manage, UNIT
class Deploy(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.home=Path(self.tmp.name)
        sdk=self.home/'.local/share/harudots'; self.source=sdk/'deployment'/UNIT; self.source.parent.mkdir(parents=True); self.source.write_bytes(b'unit')
        py=sdk/'.venv/bin/python'; py.parent.mkdir(parents=True); py.touch(); self.target=self.home/'.config/systemd/user'/UNIT; self.run=Mock()
    def test_install(self):
        manage('install',self.home,self.run); self.assertEqual(self.target.read_bytes(),b'unit'); self.run.assert_called_once_with(['systemctl','--user','daemon-reload'],check=True)
    def test_no_overwrite(self):
        manage('install',self.home,self.run)
        with self.assertRaises(FileExistsError): manage('install',self.home,self.run)
    def test_remove(self):
        manage('install',self.home,self.run); manage('remove',self.home,self.run); self.assertFalse(self.target.exists()); self.assertTrue(self.source.exists())
    def test_modified(self):
        manage('install',self.home,self.run); self.target.write_bytes(b'other')
        with self.assertRaises(PermissionError): manage('remove',self.home,self.run)
    def test_status(self):
        manage('status',self.home,self.run); self.run.assert_called_once_with(['systemctl','--user','status',UNIT],check=True)
