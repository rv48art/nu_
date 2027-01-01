import unittest, frontend, constants, language5, binding, test_rc16
class Frontend(unittest.TestCase):
 def test_equivalent(self):
  sources=[('python','print(6 * (9 - 2))'),('javascript','console.log(6 * (9 - 2));'),('c','print_int(6 * (9 - 2));')]
  raw=[frontend.compile(s,d) for d,s in sources];self.assertEqual(raw[0],raw[1]);self.assertEqual(raw[1],raw[2]);self.assertEqual(language5.run(constants.unpack(raw[0])),[42])
 def test_native(self):
  r=test_rc16.Security().run_blob(binding.pack(frontend.compile('console.log(42);','javascript'),'pässword',True));self.assertEqual((r.returncode,r.stdout),(0,b'42\n'))
 def test_reject(self):
  for s in ['console.log(2**3);','console.log(2147483647+1);','console.log(x);','alert(1);','console.log(1/2);','console.log(1--2);']:
   with self.assertRaises((ValueError,SyntaxError)):frontend.compile(s,'javascript')
