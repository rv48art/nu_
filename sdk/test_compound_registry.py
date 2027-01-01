"""Registry and control-flow contracts for nu_ OS 1.0.81."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import api
import binding
import compound_commands as cc
import constants
import directlex
import geometric_commands
import language5
import secure
from test_compound_vm import NATIVE


def build(rows, pool=(), version=2):
    return cc.assemble(dict(cc.schema(version), code=rows, constants=list(pool)))


def execute(raw):
    return language5.run(constants.unpack(raw))


class RegistryTests(unittest.TestCase):
    def test_dictionary_history(self):
        self.assertEqual(cc.digest(), 'ae2dec911eb4d7670c149767e6cfa89a220639e9fca23db2c3db457df78a4d07')
        for v in range(2, 8):
            file = 'DIRECT_REGISTRY.json' if v == 2 else f'DIRECT_REGISTRY_V{v}.json'
            data = json.loads(Path(__file__).with_name(file).read_text())
            self.assertEqual(data['sha256'], directlex.digest(v))
            self.assertEqual(data['registry'], directlex.registry(v))

    def test_version_and_arity_guards(self):
        spec = dict(cc.schema(), constants=[], code=[['arc:relu-square'], [0]])
        for bad in [dict(spec, **{key: value}) for key, value in cc.schema(1).items()] + [
            dict(spec, compound_version=True), dict(spec, version=7.0),
            dict(spec, code=[[281, 1]]), dict(spec, code=[[281.0]]),
            dict(spec, code=[[274], [256, 0]]), dict(spec, code=[[274, 0], [256]]),
            dict(spec, code=[['arc:unknown']]), dict(spec, code=[['jz', True]]),
            dict(spec, code=[['jump', 1]]), dict(spec, code=[['call', -1]]),
            dict(spec, code=[[0]] * 65537),
        ]:
            with self.assertRaises(ValueError):
                cc.assemble(bad)
        with self.assertRaises(ValueError):
            build([[281], [0]], version=1)

    def test_direct_and_symbol_forms(self):
        aliases = {v: k for k, v in geometric_commands.PATTERNS.items()}
        for number, (opcode, name, _, pair) in directlex.COMPOUND.items():
            literal = build([[name], [0]])
            self.assertEqual(literal[-2:], bytes((opcode, 0)))
            for form in ([[number]], [[chr(0xe000 + number)]],
                         [[op] for op in pair], [[aliases.get(op, 'sqrt')] for op in pair]):
                self.assertEqual(build(form + [[0]]), literal)

    def test_all_branch_forms_preserve_second_entry(self):
        for op in (12, 'jz', chr(0xe000 + 14)):
            source = [[op, 2], [274], [256], [0]]
            self.assertEqual(build(source), build(source, version=1))
        # A jump straight to square on a negative value must not execute ReLU.
        self.assertEqual(execute(build([[1, 0], [12, 3], [274], [256], [11], [0]], [-3])), [9])

    def test_forward_and_backward_relocation(self):
        rows = [['const', 0], ['store', 0], ['load', 0], [256], ['sqrt'], [1, 1], ['sub'],
                ['store', 0], ['load', 0], ['jz', 11], ['jump', 2], ['load', 0], [11], [0]]
        original = copy.deepcopy(rows)
        self.assertEqual(execute(build(rows, [4, 1])), [0])
        self.assertEqual(rows, original)
        # This call crosses a fused pair and returns to a second one.
        rows = [[1, 0], [14, 6], [274], [256], [11], [0], [256], [25], [15]]
        self.assertEqual(execute(build(rows, [-4])), [16.0])
        self.assertEqual(execute(build(rows, [-4], 1)), [16.0])

    def test_relocation_across_varint_boundary(self):
        rows = [[12, 128]] + [[274], [256]] * 63 + [[19], [0]]
        compact = build(rows)
        self.assertEqual(compact[4:6], bytes((12, 65)))
        self.assertEqual(len(build(rows, version=1)) - len(compact), 64)
        self.assertEqual(execute(compact), [])

    def test_payload_bytes_do_not_select_registry(self):
        # The integer's ZigZag varint and non-ASCII text both contain 0x99.
        for pool in ([-141], ['\u00d9'], [1.0, '\u00d9']):
            raw = build([[1, 0], [11], [0]], pool)
            self.assertIn(b'\x99', raw)
            self.assertEqual(secure.unpack(binding.pack(raw))[1][4:36], bytes.fromhex(directlex.digest(6)))

    def test_sentinel_bytes_inside_operands(self):
        raw = build([[1, 0], [3, 153], [2, 153], [11], [0]], [1])
        self.assertIn(b'\x99', raw)
        self.assertEqual(secure.unpack(binding.pack(raw))[1][4:36], bytes.fromhex(directlex.digest(6)))
        self.assertEqual(execute(raw), [1])

    def test_api_round_trip(self):
        catalog = api.dispatch({'op': 'compound_registry'})
        self.assertEqual(len(catalog.pop('commands')), 30)
        self.assertEqual(catalog, cc.schema())
        program = dict(catalog, constants=[-6], code=[[1, 0], ['arc:square-sqrt'], [11], [0]])
        blob = api.binary(api.dispatch(dict(op='assemble_compound', program=program))['data'])
        self.assertEqual(execute(binding.unpack(blob)), [6.0])
        self.assertEqual(secure.unpack(blob)[1][4:36], bytes.fromhex(directlex.digest(7)))
        self.assertEqual(api.dispatch({'op': 'registry'})['digest'], directlex.digest(6))

    def test_wrong_version_binding(self):
        raw = build([[1, 0], [281], [11], [0]], [3])
        wrong = secure.pack(b'HDR1' + bytes.fromhex(directlex.digest(6)) + raw, 1)
        with self.assertRaises(ValueError):
            binding.unpack(wrong)

    @unittest.skipUnless(NATIVE.is_file(), 'build native for bound container comparisons')
    def test_encrypted_dispatch(self):
        raw = build([[1, 0], ['arc:relu-square'], [11], [0]], [4])
        blob = binding.pack(raw, 'test only', poly=True)
        self.assertEqual(binding.unpack(blob, 'test only'), raw)
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'program.hdd'
            p.write_bytes(blob)
            r = subprocess.run([NATIVE, '--secure', p], input=b'test only', capture_output=True, timeout=10)
            self.assertEqual((r.returncode, r.stdout), (0, b'16\n'))

    @unittest.skipUnless(NATIVE.is_file(), 'build native for bound container comparisons')
    def test_native_registry_contract(self):
        raw = build([[1, 0], [281], [11], [0]], [3])
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'program.hdd'
            for v, status, output in [(7, 0, b'9\n'), (6, 1, b'')]:
                p.write_bytes(secure.pack(b'HDR1' + bytes.fromhex(directlex.digest(v)) + raw, 1))
                r = subprocess.run([NATIVE, p], capture_output=True, timeout=5)
                self.assertEqual((r.returncode, r.stdout), (status, output))
