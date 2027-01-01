import unittest,language5,test06
class NativeCollections(unittest.TestCase):
 def check(self,src):
  raw=language5.compile(src); r=test06.Native().run_raw(raw); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(r.stdout.splitlines(),[str(x) for x in language5.run(raw)])
 def test_unicode(self): self.check('s="你好"+"Haru"\nprint(s)\nprint(len(s))\nprint(s[-5])')
 def test_arrays(self): self.check('a=[[1,2],[3,4]]\na[1][0]=9\nprint(a[1][0])\nprint(len(a))\nprint(a[-1][-1])')
 def test_empty(self): self.check('a=[]\nif a:\n print(1)\nelse:\n print(0)\nprint(len(""))')
 def test_bounds(self): self.assertNotEqual(test06.Native().run_raw(language5.compile('a=[1]\nprint(a[2])')).returncode,0)
 def test_arena(self): self.assertEqual(test06.Native().run_raw(language5.compile('i=0\nwhile i<5000:\n a="'+ 'x'*2000 +'"+"y"\n i=i+1')).returncode,0)
