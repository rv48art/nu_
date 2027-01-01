"""Verify the 1.0.89 two-step budget on the earlier desktop fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import compound_commands as compounds
import constants
import directlex
import language5


NATIVE = Path(__file__).with_name("native.exe" if os.name == "nt" else "native").resolve()
RELU_SQUARE = "arc:relu-square"
SQUARE_SQRT = "arc:square-sqrt"
SUM_RELU = "wave:sum3-relu"
DOT_RELU = "wave:dot3-relu"
MEAN_RELU = "ring:mean-relu"
ENCODINGS = {
    RELU_SQUARE: (153, 146, 128),
    SQUARE_SQRT: (154, 128, 25),
    SUM_RELU: (155, 130, 146),
    DOT_RELU: (156, 145, 146),
    MEAN_RELU: (157, 141, 146),
}
VALID = (
    (RELU_SQUARE, [-7], 0.0),
    (RELU_SQUARE, [-0.0], 0.0),
    (RELU_SQUARE, [2.5], 6.25),
    (RELU_SQUARE, [2**32], float(2**64)),  # ReLU converts to float first.
    (SQUARE_SQRT, [-9], 9.0),
    (SQUARE_SQRT, [1e-200], 0.0),  # Square underflows. abs(x) would differ.
    (SUM_RELU, [3, -9, 2], 0.0),
    (SUM_RELU, [1.0, 1e20, -1e20], 1.0),  # Right associative.
    (DOT_RELU, [2, -3, 5, 7, 11, 13], 46.0),
    (DOT_RELU, [-1, -2, -3, 4, 5, 6], 0.0),
    (MEAN_RELU, [[-7, 2]], 0.0),
    (MEAN_RELU, [[-2, 4, 7]], 3.0),
)
INVALID = (
    (RELU_SQUARE, ["2"]),
    (RELU_SQUARE, [1e308]),
    (SQUARE_SQRT, [2**32]),
    (SQUARE_SQRT, [-1e308]),
    (SUM_RELU, [-1, 2**63 - 1, 1]),  # Intermediate overflows, final sum would fit.
    (SUM_RELU, [0.0, -1e308, -1e308]),
    (DOT_RELU, [-1e308, 0, 0, 2, 0, 0]),
    (MEAN_RELU, [[-1e308, -1e308]]),
    (MEAN_RELU, [[]]),
    (MEAN_RELU, [[1, "2"]]),
    (MEAN_RELU, [4]),
)


def programs(pool, rows):
    """Return compact and legacy bytecode built from the same source."""
    def assemble(version, variant):
        return compounds.assemble(dict(
            version=version, dictionary=directlex.digest(version),
            compound_version=variant, compound_dictionary=compounds.digest(variant),
            constants=pool, code=rows,
        ))
    return assemble(7, 2), assemble(6, 1)


def expression(name, args):
    array = name == MEAN_RELU and isinstance(args[0], list)
    pool = args[0] if array else args
    rows = [[1, i] for i in range(len(pool))]
    if array:
        rows.append([16, len(pool)])
    rows.extend([[name], [11], [0]])
    return programs(pool, rows), len(rows)


def malformed():
    for opcode in range(153, 158):
        yield b"VM5\0" + bytes([opcode, 0])  # Missing stack inputs.
    for opcode in (158, 159, 255):
        yield b"VM5\0\0" + bytes([opcode])  # Decode even beyond halt.
    yield b"VM6\1\0\2\1\0\x99"  # No halt after a valid compound.
    yield b"VM6\1\0\2\1\0\x99\x01"  # Truncated next operand.


class CompoundVM(unittest.TestCase):
    def test_exact_encodings(self):
        for name, (opcode, first, second) in ENCODINGS.items():
            with self.subTest(name=name):
                compact, old = programs([], [[name], [0]])
                self.assertEqual(compact, b"VM5\0" + bytes([opcode, 0]))
                self.assertEqual(old, b"VM5\0" + bytes([first, second, 0]))

    def test_numeric_results_and_dispatch_budget(self):
        for name, args, expected in VALID:
            with self.subTest(name=name, args=args):
                pair, steps = expression(name, args)
                compact, old = map(constants.unpack, pair)
                self.assertEqual(len(pair[0]), len(pair[1]) - 1)
                with self.assertRaisesRegex(ValueError, "instruction limit"):
                    language5.run(compact, limit=steps)
                result, = language5.run(compact, limit=steps + 1)
                reference, = language5.run(old, limit=steps + 1)
                self.assertEqual(result.hex(), reference.hex())
                self.assertEqual(result.hex(), expected.hex())
                with self.assertRaisesRegex(ValueError, "instruction limit"):
                    language5.run(old, limit=steps)

    def test_invalid_operands(self):
        for name, args in INVALID:
            with self.subTest(name=name, args=args):
                pair, _ = expression(name, args)
                for raw in pair:
                    with self.assertRaises(ValueError):
                        language5.run(constants.unpack(raw))

    def test_malformed_programs(self):
        for raw in malformed():
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                language5.run(constants.unpack(raw))


@unittest.skipUnless(NATIVE.is_file(), "build the native VM to run C comparisons")
class NativeCompoundVM(unittest.TestCase):
    def execute(self, raw, expected_status=0):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "program.vm"
            path.write_bytes(raw)
            result = subprocess.run([str(NATIVE), str(path)], capture_output=True, timeout=5)
        self.assertEqual(result.returncode, expected_status, result.stderr)
        return result.stdout

    def test_native_results(self):
        for name, args, expected in VALID:
            with self.subTest(name=name, args=args):
                (compact, old), _ = expression(name, args)
                result = self.execute(compact)
                self.assertEqual(result, self.execute(old))
                self.assertEqual(float(result), expected)

    def test_native_errors(self):
        for name, args in INVALID:
            with self.subTest(name=name, args=args):
                pair, _ = expression(name, args)
                for raw in pair:
                    self.assertEqual(self.execute(raw, 1), b"")
        for raw in malformed():
            with self.subTest(raw=raw):
                self.assertEqual(self.execute(raw, 1), b"")

    def test_native_dispatch_budget(self):
        # Fused pairs still cost two dispatches, so both versions exceed 100,000 steps.
        compact, old = programs([12000, 1], [
            [1, 0], [3, 0],
            [2, 0], [SQUARE_SQRT], [1, 1], [5], [3, 0], [2, 0], [13, 10], [12, 2],
            [2, 0], [11], [0],
        ])
        self.assertEqual(self.execute(compact, 1), b"")
        self.assertEqual(self.execute(old, 1), b"")


if __name__ == "__main__":
    unittest.main()
