import unittest
from unittest.mock import Mock,patch
import isolated
class SandboxTests(unittest.TestCase):
 def test_fail_closed(self):
  with patch('isolated.shutil.which',return_value=None),patch('isolated.subprocess.Popen') as spawn:
   with self.assertRaisesRegex(RuntimeError,'refusing'):
    isolated.execute(Mock(),'id',b'x',b'sig','isolated.py',sandbox=True)
   spawn.assert_not_called()
