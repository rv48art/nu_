# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify frozen inputs and unpack the editable offline model backends."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import shutil
import tarfile
import zipfile

HERE=Path(__file__).resolve().parent
SOURCES={'llama-source.tar.gz':'llama.cpp-7b923e60af99239b876f33c192b736623ab573cf',
         'whisper.tar.gz':'whisper.cpp-96ec4d9823e9d0211944172da35f9f29134af990'}


def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def verify(inputs,linux=True):
    entries=json.loads((HERE/'inputs.json').read_text('utf8'))
    for name,(_,sha,size) in entries.items():
        if not linux and name.endswith('.whl'):continue
        src=inputs/name
        if not src.is_file() or src.is_symlink() or src.stat().st_size!=size or digest(src)!=sha:
            raise ValueError('Check the model input '+name)
    return entries


def safe(name):
    parts=PurePosixPath(name).parts
    if not name or ':' in name or name.startswith('/') or '\\' in name or '..' in parts:raise ValueError(name)
    return parts


def restore(inputs,dest,linux=True):
    pins=verify(inputs,linux)
    dest.mkdir(parents=True,exist_ok=False)
    for name,root in SOURCES.items():
        with tarfile.open(inputs/name,'r:gz') as t:
            for m in t:
                parts=safe(m.name)
                if parts[0]!=root or not (m.isfile() or m.isdir()):raise ValueError('Unsafe source path.')
                if m.isdir():continue
                dst=dest.joinpath('llama' if name.startswith('llama') else 'whisper',*parts[1:])
                dst.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(m) as src,dst.open('xb') as f:shutil.copyfileobj(src,f)
    if linux:
        with zipfile.ZipFile(inputs/next(k for k in pins if k.endswith('.whl'))) as z:
            for entry in z.infolist():
                parts=safe(entry.filename)
                if parts[:2]!=('cmake','data') or entry.is_dir():continue
                file=dest.joinpath('cmake',*parts[2:])
                file.parent.mkdir(parents=True,exist_ok=True)
                with z.open(entry) as src,file.open('xb') as f:shutil.copyfileobj(src,f)
                if parts[2]=='bin':file.chmod(0o755)
    print('Offline model sources verified and ready.')


def transfer(inputs,dest):
    pins=verify(inputs)
    dest.mkdir(parents=True,exist_ok=True)
    for name,(_,sha,size) in pins.items():
        file=dest/name
        if not file.exists():
            with (inputs/name).open('rb') as src,file.open('xb') as dst:shutil.copyfileobj(src,dst)
        if file.stat().st_size!=size or digest(file)!=sha:raise ValueError('Changed input '+name)
    print('Copied and checked both models, their backends and CMake.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--windows',action='store_true')
    p.add_argument('--copy',action='store_true')
    args=p.parse_args()
    if args.copy:transfer(args.inputs.resolve(),args.dest.resolve())
    else:restore(args.inputs.resolve(),args.dest.resolve(),not args.windows)
