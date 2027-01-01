import unittest,language5,test06
class GC(unittest.TestCase):
 def test_nested_roots(self):
  src='keep=[["你好",2],[3,4]]\ni=0\nwhile i<5000:\n a="'+'x'*2000+'"+"y"\n i=i+1\nprint(keep[0][0])\nprint(keep[1][1])\nprint(i)'
  r=test06.Native().run_raw(language5.compile(src));self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout,'你好\n4\n5000\n')
 def test_live_limit(self):
  src='a=[]\ni=0\nwhile i<5000:\n a=[a,"'+'x'*2000+'"+"y"]\n i=i+1'
  r=test06.Native().run_raw(language5.compile(src));self.assertNotEqual(r.returncode,0)
