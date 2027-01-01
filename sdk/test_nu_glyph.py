import unittest, xml.etree.ElementTree as ET
import nu_glyph, polymorph
class GlyphTests(unittest.TestCase):
 def test_all(self):
  glyphs=[nu_glyph.glyph(r['id']) for r in polymorph.catalog()]
  self.assertEqual(len(set(glyphs)),54)
  for g in glyphs: self.assertEqual(len(ET.fromstring(g).findall('{http://www.w3.org/2000/svg}circle')),8)
 def test_invalid(self):
  for n in (-1,999,True):
   with self.assertRaises(ValueError): nu_glyph.glyph(n)
 def test_deterministic(self):
  for r in polymorph.catalog(): self.assertEqual(nu_glyph.glyph(r['id']),nu_glyph.glyph(r['id']))
