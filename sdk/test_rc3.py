import unittest,language5
import test06
class NativeCalls(unittest.TestCase):
 def test_calls(self):
  for source in ['def square(x):\n return x*x\nprint(square(9))','def f(x):\n if x<2:\n  return 1\n return x*f(x-1)\nprint(f(6))','x=9\ndef f(x):\n return x+1\nprint(f(2))\nprint(x)']:
   raw=language5.compile(source); r=test06.Native().run_raw(raw); self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(list(map(int,r.stdout.splitlines())),language5.run(raw))
 def test_depth(self):
  raw=language5.compile('def f(x):\n return f(x)\nprint(f(1))');self.assertNotEqual(test06.Native().run_raw(raw).returncode,0)
 def test_return_without_call(self):
  self.assertNotEqual(test06.Native().run_raw(b'VM5\0\x0f').returncode,0)
