# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux-only checks, entirely within a fresh private XDG tree per test."""
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import profile_store as store


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=str(base / "config"), XDG_DATA_HOME=str(base / "data"))
        env.start()
        self.addCleanup(env.stop)
        self.path = base / "data/nu_/auku_/memory.dat"
        self.key = base / "config/nu_/auku_/profile.key"
        self.data = {"sample": "Synthetic only \u03bb \U0001f603", "votes": [True, None, 1, 0.125]}

    def test_roundtrip(self):
        self.assertEqual(store.load(self.path), {})
        self.assertFalse(self.key.exists())
        self.assertFalse(self.path.parent.exists())
        store.save(self.path, self.data)
        first = self.path.read_bytes()
        self.assertNotIn(b"Synthetic only", first)
        self.assertEqual(len(self.key.read_bytes()), 32)
        for file in (self.path, self.key):
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(file.parent.stat().st_mode), 0o700)
        self.assertEqual(store.load(self.path), self.data)
        store.save(self.path, self.data)
        self.assertNotEqual(first, self.path.read_bytes())
        self.assertEqual(store.load(self.path), self.data)

    def rejected(self):
        for fn, args in [(store.load, (self.path,)), (store.save, (self.path, {}))]:
            with self.assertRaises((ValueError, OSError)):
                fn(*args)

    def test_key_damage_or_loss(self):
        store.save(self.path, self.data)
        frame = self.path.read_bytes()
        valid = self.key.read_bytes()
        for bad in (b"", valid[:-1], bytes([valid[0] ^ 1]) + valid[1:]):
            self.key.write_bytes(bad)
            self.rejected()
            self.assertEqual(self.key.read_bytes(), bad)
        self.key.unlink()
        self.rejected()
        self.assertFalse(self.key.exists())
        self.assertEqual(self.path.read_bytes(), frame)

    def test_corruption(self):
        store.save(self.path, self.data)
        frame = self.path.read_bytes()
        for damaged in (b"", b"{}", frame[:-1], frame+b"x", frame[:-1]+bytes([frame[-1] ^ 1]),
                        b"x" * (store.MAX_BYTES + 1)):
            self.path.write_bytes(damaged)
            self.rejected()
            self.assertEqual(self.path.read_bytes(), damaged)

    def test_privacy_and_symlinks(self):
        store.save(self.path, self.data)
        for item, mode in ((self.path, 0o600), (self.key, 0o600),
                           (self.path.parent, 0o700), (self.key.parent, 0o700)):
            item.chmod(mode | 0o044)
            self.rejected()
            item.chmod(mode)
            other = item.with_suffix(".original")
            item.rename(other)
            item.symlink_to(other)
            self.rejected()
            item.unlink()
            other.rename(item)
            self.assertEqual(store.load(self.path), self.data)

    def test_invalid_input_and_interrupted_update(self):
        store.save(self.path, self.data)
        for obj in ([], {"x": float("inf")}, {"x": "z"*store.MAX_BYTES}):
            with self.assertRaises((TypeError, ValueError)):
                store.save(self.path, obj)
        for op in ("replace", "fsync"):
            with patch.object(store.os, op, side_effect=OSError("Synthetic failure")):
                with self.assertRaises(OSError):
                    store.save(self.path, {"new": True})
            self.assertEqual(store.load(self.path), self.data)
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
