# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a common Android font resource and typed resource IDs for each nu_ app."""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / "typography/fonts"

def link(run, aapt, platform, source, out, apk, qa):
    args = [aapt, "link", "--manifest", source / "AndroidManifest.xml", "-I", platform, "-o", apk]
    if qa:
        run(*args)
        return []

    # Use one canonical TTF, packaged offline as a resource for both XML and Canvas.
    res = out / "resources"
    shutil.copytree(source / "res", res)
    (res / "font").mkdir(exist_ok=True)
    shutil.copyfile(FONTS / "NuMono-Regular.ttf", res / "font/nu_mono.ttf")
    (res / "values").mkdir(exist_ok=True)
    shutil.copyfile(HERE / "nu_dialogs.xml", res / "values/nu_dialogs.xml")
    assets = out / "notices"
    (assets / "fonts").mkdir(parents=True)
    shutil.copyfile(FONTS / "OFL.txt", assets / "fonts/OFL.txt")
    generated = out / "generated"
    generated.mkdir()
    run(aapt, "compile", "--dir", res, "-o", out / "res.zip")
    run(*args, "-0", "ttf", "-A", assets, "--java", generated,
        "--custom-package", "art.nu.type", out / "res.zip")
    return [generated / "art/nu/type/R.java"]
