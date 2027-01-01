import unittest, subprocess, json, base64, tempfile, pathlib, sys
import binding, directlex

class Interoperability(unittest.TestCase):
 def test_cli_five_dialects(self):
  cases=[('python','print(6*7)'),('javascript','console.log(6*7);'),('c','print_int(6*7);'),('rust','println!("{}", 6*7);'),('java','System.out.println(6*7);')]
  blobs=[]
  for dialect,source in cases:
   p=subprocess.run([sys.executable,'api.py'],input=json.dumps(dict(op='compile_dialect',dialect=dialect,source=source)),text=True,capture_output=True,check=True)
   blobs.append(base64.b64decode(json.loads(p.stdout)['result']['data']))
  self.assertTrue(all(b==blobs[0] for b in blobs))
  with tempfile.TemporaryDirectory() as d:
   f=pathlib.Path(d)/'program.hdd';f.write_bytes(blobs[0]);p=subprocess.run(['./native',str(f)],capture_output=True,check=True);self.assertEqual(p.stdout,b'42\n')
 def test_registry_discovery(self):
  p=subprocess.run([sys.executable,'api.py'],input='{"op":"registry"}',text=True,capture_output=True,check=True)
  self.assertEqual(json.loads(p.stdout)['result']['digest'],directlex.digest(6))
