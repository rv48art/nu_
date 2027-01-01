"""Locate large, independently pinned AOSP inputs after a build-disk move.

The caller still verifies the full image and Android metadata. Validating sizes
and local paths here avoids selecting silently truncated files for a rebuild.
"""
from pathlib import Path
import os
def local_or_asset(local,asset,expected_size):
    src=local
    if not os.path.lexists(src):
        root=Path(os.environ['NU_ASSETS'])
        if not root.is_absolute() or root!=root.resolve():
            raise ValueError('NU_ASSETS must be an absolute physical path')
        src=root/asset
        if not src.is_relative_to(root) or src.name!=local.name:
            raise ValueError('Unexpected asset name')
    if not src.is_absolute() or src.resolve()!=src or not src.is_file() or src.stat().st_size!=expected_size:
        raise ValueError('Missing or incomplete reference '+local.name)
    return src
def x86(folder):
    return local_or_asset(folder/'system.img','Emulator/reference/x86_64/system.img',2737831936)
def arm(folder):
    name='aosp_cf_arm64_only_phone-img-17174557.zip'
    return local_or_asset(folder/name,'reference/'+name,1314229765)
