import unittest
import zlib
import xml.etree.ElementTree as ET
import nu_language as n


class Language(unittest.TestCase):
    def test_inventory(self):
        names = list(n.NAMES) + list(n.geo.PATTERNS)
        self.assertEqual(len(set(n.glyph(name) for name in names)), 84)
        for name in names:
            ET.fromstring(n.glyph(name))
            op = n.TOKENS[name]
            arg = ' end' if op in (12,13,14) else ' 0' if op in n.vm.ARG else ''
            suffix = arg + '\nend:\nhalt'
            self.assertEqual(n.compile_text(name+suffix), n.compile_text(chr(0xe000+op)+suffix))
        for row in n.CATALOG:
            self.assertEqual(n.TOKENS[row['pattern']], row['id'])

    def test_program(self):
        text = 'push 6\nstore 0\nloop:\nload 0\nsquare\nsqrt\npush 1\nsub\nstore 0\nload 0\njz end\njump loop\nend:\nload 0\nprint\nhalt'
        raw = n.compile_text(text)
        for blob in n.candidates(raw):
            self.assertEqual(n.unpack(blob), raw)
            self.assertEqual(n.execute(blob), [0])
            self.assertEqual(n.execute(blob, True), ['0'])

    def test_blocks(self):
        for size in (1, 30, 500):
            raw = n.compile_text('push 1\npop\n'*size+'push "nu_"\nprint\nhalt')
            self.assertEqual(len(n.minimize(raw)), min(map(len,n.candidates(raw))))
            for blob in n.candidates(raw):
                self.assertEqual(n.execute(blob), ['nu_'])
                self.assertEqual(n.execute(blob, True), ['nu_'])

    def test_invalid(self):
        for text in ['jump missing', 'x:\nx:\nhalt','store 4096','print 1','push true','push 1\njz bad\nbad:']:
            with self.assertRaises(ValueError):
                n.compile_text(text)
        raw = n.packed(n.compile_text('push 4\nprint\nhalt'))
        for blob in [raw[:-1], raw+b'\0', b'NP1', b'NZ1'+zlib.compress(raw)+b'x',
                     b'NZ1'+zlib.compress(bytes(n.LIMIT+1))]:
            with self.assertRaises(ValueError):
                n.unpack(blob)
