# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the release APK payloads with an independently signed rebuild, without installing them."""
from argparse import ArgumentParser
import hashlib
from pathlib import Path
import sys
import zipfile

APPS = Path(__file__).resolve().parents[3] / "apps"
NAMES = ("nu_Guard_0.3.3.apk", "nu_Home_0.4.3.apk", "nu_Yolk_Volt_0.1.1.apk", "nu_Paradise_Globe_0.1.1.apk", "nu_Shamwui_0.1.1.apk", "Oidar_0.1.2.apk")
SIGNATURES = {"META-INF/NU-HOME.SF","META-INF/NU-HOME.RSA","META-INF/MANIFEST.MF"}


def records(file):
    rows = {}
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        if len(set(names)) != len(names) or len(names) > 512:
            raise ValueError("Unexpected entry list in " + file.name)
        if sum(info.file_size for info in z.infolist()) > 1200 * 1024**2:
            raise ValueError("Unexpected package size")
        for info in z.infolist():
            name = info.filename
            if (name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")
                    or info.file_size > 800 * 1024**2):
                raise ValueError("Unexpected package member")
            if name in SIGNATURES:
                continue
            with z.open(info) as member:
                rows[name] = (info.file_size, hashlib.file_digest(member, "sha256").hexdigest())
    return rows


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("rebuilt", type=Path, help="Builder's out directory")
    folder = parser.parse_args().rebuilt
    try:
        for name in NAMES:
            if (folder / name).samefile(APPS / name):
                raise ValueError("Choose a separate build output")
            original, rebuilt = records(APPS / name), records(folder / name)
            changes = sorted(key for key in original.keys() | rebuilt.keys()
                             if original.get(key) != rebuilt.get(key))
            print(name, len(original), "payloads,", len(changes), "differences", flush=True)
            if changes:
                raise ValueError("Changed entries: " + repr(changes[:8]))
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print("Comparison failed:", exc, file=sys.stderr)
        return 1
    print("All six application payloads match. Verify signing certificates separately with apksigner.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
