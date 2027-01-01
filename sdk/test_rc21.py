import random, unittest, language5, constants, test06
class Differential(unittest.TestCase):
 def test_arithmetic_differential(self):
  rng=random.Random(2101)
  for _ in range(100):
   a,b,c=[rng.randrange(-1000,1001) for _ in range(3)]
   raw=language5.compile(f'print(({a}+{b})*{c})')
   expected=language5.run(raw)
   for blob in (raw,constants.pack(raw)):
    r=test06.Native().run_raw(blob)
    self.assertEqual(r.returncode,0,r.stderr)
    self.assertEqual([int(x) for x in r.stdout.splitlines()],expected)
 def test_mutated_compact(self):
  rng=random.Random(2102)
  raw=constants.pack(language5.compile('print(42)'))
  for _ in range(300):
   b=bytearray(raw); b[rng.randrange(len(b))]^=1<<rng.randrange(8)
   r=test06.Native().run_raw(b)
   self.assertIn(r.returncode,(0,1),r.stderr)
