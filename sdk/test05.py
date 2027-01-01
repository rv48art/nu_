import unittest, language5 as l, secure
class Tests(unittest.TestCase):
 def runsrc(self,s): return l.run(l.compile(s))
 def test_float(self): self.assertEqual(self.runsrc('print(3/2)\nprint(2.5*4)'),[1.5,10.0])
 def test_nested(self): self.assertEqual(self.runsrc('a=[[1,2],[3,4]]\na[1][0]=9\nprint(a[1][0])'),[9])
 def test_math(self): self.assertEqual(self.runsrc('print(sqrt(9))\nprint(sin(0))\nprint(cos(0))'),[3.,0.,1.])
 def test_secure(self): self.assertEqual(l.run(secure.unpack(secure.pack(l.compile('print(1.25)'),1,'test',True),'test',True)[1]),[1.25])
 def test_no_import(self):
  with self.assertRaises(ValueError): l.compile('import os')
 def test_nonfinite(self):
  with self.assertRaises(ValueError): l.compile('print(1e999)')
