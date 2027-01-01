import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import foldervault as f
class AtomicFolder(unittest.TestCase):
 def test_no_replace(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; b=p/'b'; a.mkdir(); b.mkdir(); (a/'x').touch()
   with self.assertRaises(FileExistsError): f.publish_tree(a,b)
   self.assertTrue((a/'x').exists()); self.assertEqual(list(b.iterdir()),[])
 def test_publish(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; a.mkdir(); (a/'x').touch(); f.publish_tree(a,p/'b')
   self.assertFalse(a.exists()); self.assertTrue((p/'b'/'x').exists())
 def test_race(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; a.mkdir(); (a/'x').touch(); k=b'x'*32; f.seal(a,p/'enc',k)
   original=f.publish_tree
   def race(stage,dest):
    dest.mkdir(); (dest/'keep').touch(); original(stage,dest)
   with patch('foldervault.publish_tree',side_effect=race):
    with self.assertRaises(FileExistsError): f.unlock(p/'enc',p/'out',k)
   self.assertEqual([x.name for x in (p/'out').iterdir()],['keep'])
   self.assertEqual({x.name for x in p.iterdir()},{'a','enc','out'})
