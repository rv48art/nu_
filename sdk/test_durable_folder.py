import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import foldervault as f
class DurableFolder(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; a.mkdir(); (a/'nested').mkdir(); (a/'nested'/'x').write_bytes(b'hello'); k=b'x'*32
   f.seal(a,p/'enc',k); f.unlock(p/'enc',p/'out',k)
   self.assertEqual((p/'out'/'nested'/'x').read_bytes(),b'hello')
 def test_sync_failure_before_publish(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; a.mkdir(); (a/'x').touch(); k=b'x'*32; f.seal(a,p/'enc',k)
   with patch('foldervault.sync_tree',side_effect=OSError('sync failed')):
    with self.assertRaises(OSError): f.unlock(p/'enc',p/'out',k)
   self.assertEqual({x.name for x in p.iterdir()},{'a','enc'})
 def test_sync_order(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); a=p/'a'; a.mkdir(); (a/'x').touch(); k=b'x'*32; f.seal(a,p/'enc',k)
   events=[]; sync=f.sync_tree; publish=f.publish_tree
   def s(*args): events.append('sync'); sync(*args)
   def r(*args): events.append('publish'); publish(*args)
   with patch('foldervault.sync_tree',side_effect=s),patch('foldervault.publish_tree',side_effect=r): f.unlock(p/'enc',p/'out',k)
   self.assertEqual(events,['sync','publish'])
