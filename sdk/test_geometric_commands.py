import unittest, geometric_commands as g, directlex
import xml.etree.ElementTree as ET
class GeometryTests(unittest.TestCase):
 def test_unique(self):
  self.assertEqual(len(g.PATTERNS),25)
  self.assertEqual(len(set(g.glyph(p) for p in g.PATTERNS)),25)
  for p in g.PATTERNS: ET.fromstring(g.glyph(p))
 def test_assembly(self):
  for p,n in g.PATTERNS.items():
   s=dict(version=6,dictionary=directlex.digest(6),constants=[],code=[[p]])
   self.assertEqual(g.assemble(s),directlex.assemble(dict(s,code=[[n]])))
 def test_invalid(self):
  with self.assertRaises(ValueError): g.resolve('unknown')
  with self.assertRaises(ValueError): g.assemble(dict(version=6,dictionary='bad',code=[]))
