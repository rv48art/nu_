import unittest,language,secure
from pathlib import Path
class Tests(unittest.TestCase):
 def test_demo(self): self.assertEqual(language.run(language.compile(Path('demo04.py').read_text())),[4,9,16,'HaruDots'])
 def test_recursive(self): self.assertEqual(language.run(language.compile('def f(n):\n if n < 2:\n  return 1\n return n*f(n-1)\nprint(f(5))')),[120])
 def test_secure(self):
  b=language.compile('print("hello")'); self.assertEqual(language.run(secure.unpack(secure.pack(b,1,'test',True),'test',True)[1]),['hello'])
 def test_host_denied(self):
  with self.assertRaises(ValueError): language.compile('import os')
 def test_limit(self):
  with self.assertRaises(ValueError): language.run(language.compile('while 1:\n x=1'),100)
 def test_unicode(self): self.assertEqual(language.run(language.compile('print("你好")')),['你好'])
if __name__=='__main__': unittest.main()
