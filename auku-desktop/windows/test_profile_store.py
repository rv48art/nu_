# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import profile_store as store


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "nested" / "test.bin"
        self.data = {"sample": "Synthetic only \u03bb \U0001f603", "votes": [True, None, 1, 0.125]}

    def test_roundtrip(self):
        self.assertEqual(store.load(self.path), {})
        self.assertFalse(self.path.parent.exists())
        store.save(self.path, self.data)
        self.assertEqual(store.load(self.path), self.data)
        self.assertNotIn(b"Synthetic only", self.path.read_bytes())
        store.save(self.path, {"next": 2})
        self.assertEqual(store.load(self.path), {"next": 2})

    def test_corruption(self):
        store.save(self.path, self.data)
        frame = self.path.read_bytes()
        bad = b"invalid"
        for damaged in (b"", b"{}", frame[:-1], frame+b"x", frame[:-40]+b"0"*40,
                        store._MAGIC + bad + hashlib.sha256(bad).digest(),
                        b"x" * (store.MAX_BYTES + 1)):
            self.path.write_bytes(damaged)
            with self.assertRaises((ValueError, OSError)):
                store.load(self.path)
            self.assertEqual(self.path.read_bytes(), damaged)

    def test_invalid_input(self):
        store.save(self.path, self.data)
        for obj in ([], {"x": float("inf")}, {"x": "z"*store.MAX_BYTES},
                    {"x": "z"*(store.MAX_BYTES-20)}):
            with self.assertRaises((TypeError, ValueError)):
                store.save(self.path, obj)
            self.assertEqual(store.load(self.path), self.data)

    def test_failed_replace_and_fsync(self):
        store.save(self.path, self.data)
        for op in ("replace", "fsync"):
            with patch.object(store.os, op, side_effect=OSError("Synthetic failure")):
                with self.assertRaises(OSError):
                    store.save(self.path, {"new": True})
            self.assertEqual(store.load(self.path), self.data)
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
