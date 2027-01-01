import unittest,lexicon,language5,constants,secure,test06
class RC8(unittest.TestCase):
 def spec(self,dialect='core',output='print'):
  return {'version':1,'dialect':dialect,'constants':[20,22],'code':[[1,0],[1,1],['+ ' .strip() if dialect!='core' else 'add'],[output],[0]]}
 def test_aliases(self):
  for d,o in [('core','print'),('python','print()'),('javascript','console.log()'),('c','print')]:
   raw=lexicon.assemble(self.spec(d,o));self.assertEqual(list(language5.run(constants.unpack(raw))),[42])
 def test_glyph_native(self):
  import json
  raw=lexicon.assemble(json.loads(__import__('pathlib').Path('symbols.json').read_text()));r=test06.Native().run_raw(secure.pack(raw,1));self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout,'42\n')
 def test_secure(self):
  raw=lexicon.assemble(self.spec());self.assertEqual(secure.unpack(secure.pack(raw,1,'test',True),'test',True),(1,raw))
 def test_invalid(self):
  for row in [[255],[1],[1,2],[12,99],[0,0],['printf()']]:
   s=self.spec();s['code']=[row];self.assertRaises(ValueError,lexicon.assemble,s)
 def test_registry(self):
  r=lexicon.registry();self.assertEqual(len(r['commands']),29);self.assertEqual(len({x['symbol'] for x in r['commands']}),29)
