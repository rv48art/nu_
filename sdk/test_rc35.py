import unittest,tempfile,pathlib,subprocess,os,signal
from unittest.mock import Mock
import isolated
class ResourceTests(unittest.TestCase):
 def run_probe(self, body):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'probe'; p.write_text('#!/usr/bin/python3\n'+body); p.chmod(0o700)
   registry=Mock(); registry.policy.return_value.public.return_value=b'key'
   return isolated.execute(registry,'id',b'program',b'sig',p)
 def test_output_limit(self):
  r=self.run_probe('import os\nwhile True: os.write(1,b"x"*65536)\n'); self.assertNotEqual(r.returncode,0); self.assertEqual(len(r.stdout),isolated.MAX_OUTPUT)
 def test_memory_limit(self):
  r=self.run_probe('try:\n x=bytearray(600*1024*1024)\nexcept MemoryError:\n print("limited")\n'); self.assertEqual(r.stdout,b'limited\n')
 def test_cpu_limit(self):
  r=self.run_probe('while True: pass\n'); self.assertEqual(r.returncode,-signal.SIGKILL)
 def test_timeout(self):
  with self.assertRaises(subprocess.TimeoutExpired): self.run_probe('import time\ntime.sleep(30)\n')
 def test_descriptor_limit(self):
  r=self.run_probe('import resource\nprint(resource.getrlimit(resource.RLIMIT_NOFILE)[0])\n'); self.assertEqual(r.stdout,b'32\n')
