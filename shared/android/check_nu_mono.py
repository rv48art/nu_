# SPDX-License-Identifier: GPL-3.0-or-later
"""Check nu_ Mono and the OFL notice in signed apps. Pass APKs or their directories."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree
import argparse
import hashlib

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "typography/fonts"
PROJECTS = {"nu_Home": "mobile", "nu_Guard": "guard", "Oidar": "oidar/android",
            "nu_Yolk_Volt": "phone/apps/yolk", "nu_Paradise_Globe": "phone/apps/globe",
            "nu_Shamwui": "phone/apps/shamwui"}

def verify(apk, title):
    entries = {"res/font/nu_mono.ttf": FONTS / "NuMono-Regular.ttf",
               "assets/fonts/OFL.txt": FONTS / "OFL.txt"}
    if title == "nu_Home":
        for name in ("NuSymbols.ttf", "NuGeometry.ttf"):
            entries["assets/" + name] = ROOT / "mobile/assets" / name
    with ZipFile(apk) as archive:
        for entry, source in entries.items():
            if archive.namelist().count(entry) != 1 or archive.read(entry) != source.read_bytes():
                raise ValueError(f"{apk.name} has an incorrect or missing {entry}")
        if b"nu_mono" not in archive.read("resources.arsc"):
            raise ValueError(f"{apk.name} has no compiled nu_mono resource")
    print("PASS", apk.name, ", ".join(entries))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("--all", action="store_true", help="Require all six apps.")
    args = parser.parse_args()
    expected = {}
    for title, source in PROJECTS.items():
        manifest = ElementTree.parse(ROOT / source / "AndroidManifest.xml")
        version = manifest.getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
        expected[f"{title}_{version}.apk"] = title
    done = set()
    for path in args.paths:
        if path.is_dir():
            files = [path / name for name in expected if (path / name).is_file()]
            if not files:
                parser.error(f"No current Android apps in {path}")
        elif path.name in expected:
            files = [path]
        else:
            parser.error(f"Unexpected APK name {path.name}")
        for apk in files:
            verify(apk, expected[apk.name])
            done.add(apk.name)
    if args.all and set(expected) != done:
        parser.error("Missing " + ", ".join(sorted(set(expected) - done)))
    print("nu_ Mono SHA-256", hashlib.sha256((FONTS / "NuMono-Regular.ttf").read_bytes()).hexdigest())

if __name__ == "__main__":
    main()
