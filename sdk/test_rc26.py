import unittest, frontend, api, binding, constants, language5, test_rc16
class MoreDialects(unittest.TestCase):
 def test_equivalent(self):
  expected=frontend.compile('print(42)','python')
  for dialect,source in [('rust','println!("{}", 6*7);'),('java','System.out.println(6*7);')]:
   raw=frontend.compile(source,dialect)
   self.assertEqual(raw,frontend.compile('print(6*7)','python'))
   self.assertEqual(language5.run(constants.unpack(raw)),[42])
   blob=api.binary(api.dispatch(dict(op='compile_dialect',source=source,dialect=dialect))['data'])
   r=test_rc16.Security().run_blob(blob,mode=False)
   self.assertEqual((r.returncode,r.stdout),(0,b'42\n'))
 def test_reject(self):
  for dialect,source in [('rust','println!("bad", 1);'),('java','System.out.println(2147483647+1);'),('java','System.out.println(x);')]:
   with self.assertRaises((ValueError,SyntaxError)): frontend.compile(source,dialect)
