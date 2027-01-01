import unittest, api, binding, constants, language5, directlex, test_rc16
class UnifiedAPI(unittest.TestCase):
 def test_dialects(self):
  for dialect,source in [('python','print(42)'),('javascript','console.log(42);'),('c','print_int(42);')]:
   blob=api.binary(api.dispatch(dict(op='compile_dialect',source=source,dialect=dialect))['data'])
   self.assertEqual(language5.run(constants.unpack(binding.unpack(blob))),[42])
   r=test_rc16.Security().run_blob(blob,mode=False);self.assertEqual((r.returncode,r.stdout),(0,b'42\n'))
 def test_extended(self):
  registry=api.dispatch({'op':'registry'});self.assertEqual(len(registry['extended']['commands']),25)
  spec=dict(version=6,dictionary=registry['digest'],constants=[7],code=[[1,0],[256],[11],[0]])
  blob=api.binary(api.dispatch(dict(op='assemble_extended',program=spec))['data'])
  self.assertEqual(language5.run(constants.unpack(binding.unpack(blob))),[49])
  spec['dictionary']='0'*64
  with self.assertRaises(ValueError):api.dispatch(dict(op='assemble_extended',program=spec))
 def test_reject(self):
  with self.assertRaises(ValueError):api.dispatch(dict(op='compile_dialect',source='alert(1);',dialect='javascript'))
