# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a portable edition from nu_ source and pinned application payloads."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT/'files/tools')]
import package as host
import add_readers

def direct(path):
    if (path != path.resolve() or path.is_symlink() or
        path.exists() and path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f'Linked build path {path.name}')
    return path

def payload(source,rel,items):
    direct(source)
    for name,wanted in items.items():
        tail=PurePosixPath(name)
        if tail.is_absolute() or '..' in tail.parts or '\\' in name or ':' in name or tail.as_posix()!=name:
            raise ValueError('Unexpected payload path')
        p=direct(source/tail)
        if not p.is_file() or host.digest(p)!=wanted:
            raise ValueError('Mismatched payload '+name)
        host.copy(p,Path(rel)/tail)
        if host.digest(host.OUT/rel/tail)!=wanted:
            raise ValueError('Copy verification failed for '+name)
    print('Checked',len(items),'files for',rel,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path,help='an intact Windows edition')
    parser.add_argument('inputs',type=Path,help='directory containing the pinned PDF and FFmpeg wheels')
    parser.add_argument('out',type=Path,help='new output folder')
    for key in ('browser','games','rights'):
        parser.add_argument('--'+key,type=Path,help='override the '+key+' input folder')
    a=parser.parse_args()
    base=direct(a.base.absolute())
    out=direct(a.out.absolute())
    if os.name!='nt' or os.path.lexists(out) or out.is_relative_to(base):
        raise ValueError('Choose a new Windows output folder outside the input kit')
    host.OUT=out
    lock=json.loads((HERE/'edition.lock.json').read_text('utf8'))
    payload(base,'.',lock['base'])
    payload((a.browser or base/'Browser').absolute(),'Browser',lock['browser'])
    payload((a.games or base/'games-full').absolute(),'games-full',lock['games'])
    payload((a.rights or base/'games-full/one').absolute(),'games-full/one',lock['rights'])
    for rel in ('sdk','studio','shared/auku','oidar/nu','desktop/model'):
        host.tree(ROOT/rel,rel)
    for name in ('Nu.java','Machine.java'):
        host.copy(ROOT/'mobile/src/art/nu/home'/name,'tools/app/'+name)
    host.copy(ROOT/'files/android/res/drawable/mark.xml','tools/app/mark.xml')
    for name in ('LICENSE','FREEWARE.md','tools/nu.py','tools/apphost.py','tools/app/Program.java','tools/app/base-x64.exe'):
        host.copy(ROOT/name,name)
    host.copy(ROOT/'files/Components.txt','notices/Files.txt')
    host.copy(HERE/'edition.lock.json','desktop/windows/edition.lock.json')
    host.launcher()
    add_readers.add(direct(a.inputs.absolute()),out)
    (out/'notices/readers.json').write_text(json.dumps(add_readers.LOCK,indent=2)+'\n',encoding='utf8')
    for title,mode in [('Oidar','oidar'),('nu_ Guard','guard'),('nu_ Files','files'),('nu_ Create','create'),('nu_ Games','games')]:
        (out/('Start '+title+'.cmd')).write_bytes(
            ('@echo off\r\nsetlocal DisableDelayedExpansion\r\nstart "" /D "%~dp0." "%~dp0Start nu_ OS.exe" --'+mode+'\r\n').encode('ascii'))
    (out/'nu_.cmd').write_bytes(
        b'@echo off\r\nsetlocal DisableDelayedExpansion\r\n"%~dp0runtime\\python.exe" -IB -X utf8 "%~dp0tools\\nu.py" %*\r\nexit /b %errorlevel%\r\n')
    for name in ('NuMono-Regular.ttf','OFL.txt'):
        if host.digest(out/'sdk/fonts'/name)!=host.digest(ROOT/'typography/fonts'/name):
            raise ValueError('Unexpected font or licence')
    for rel in ('sdk','games-full','.'):
        host.manifest(out/rel)
    print('Built the Windows edition in',out)

if __name__=='__main__':main()
