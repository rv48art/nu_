"""Verify and extract a pinned QEMU for Windows without installing packages.

Only the signed files used by the x86-64 system emulator are materialized.
They are rechecked against a separate output inventory before starting QEMU.
"""
from pathlib import Path, PurePosixPath
from contextlib import contextmanager
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.work'
LOCK=ROOT/'tools/windows-runtime.lock.json'
GPGV=WORK/'tools/gpg/bin/gpgv.exe'
GPGV_SHA='fa18faa5d476139ef4c7c87308d25cc9c16bf72bae4181e11e5d527258a32b26'
KEY_SHA='58580032786f8daa97169936b1435e36e56427170d1e4f1fd7e6aa6987403364'
SIGNER='5F944B027F7FE2091985AA2EFA11531AA0AA7F57'

def require(cond,detail):
    if not cond:raise ValueError(detail)

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validate(path,name):
    value=PurePosixPath(name)
    require(value.parts and os.name=='nt' and not value.is_absolute() and not any(
            re.fullmatch(r'(?i)(?:aux|prn|nul|con|com[0-9]|lpt[0-9])(?:\..*)?',part) for part in value.parts) and '\\' not in name and ':' not in name and name==value.as_posix()
            and all(k not in ('.','..','') and k.rstrip(' .')==k for k in value.parts),name)
    p=path.joinpath(*value.parts)
    require(p.resolve().is_relative_to(path.resolve()),name)
    return p

def signature(folder,file):
    key=folder/'keys.gpg'
    call=[GPGV,'--homedir',WORK/'gph','--status-fd','1','--keyring',key,str(file)+'.sig',file]
    out=subprocess.run(call,capture_output=True,timeout=120,check=True)
    s=out.stdout.decode('utf8')
    valid=[line.split()[-1] for line in s.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
    require(valid==[SIGNER] and not any(k in s for k in ('EXPKEYSIG','REVKEYSIG','ERRSIG','BADSIG')),file.name)

def inputs(folder,record,source=False):
    require(digest(GPGV)==GPGV_SHA,'Untrusted verification tool')
    require(digest(folder/'keys.gpg')==KEY_SHA,'Untrusted keyring')
    (WORK/'gph').mkdir(exist_ok=True)
    entries=record['sources' if source else 'packages']
    keys=set()
    if not source:
        idx=folder/'ucrt64.files'
        require(digest(idx)==record['index_sha256'],'Incorrect package index')
        signature(folder,idx)
        native={row['name']:row['sha256'] for row in json.loads((LOCK.parent/'windows-native.lock.json').read_text('utf8'))}
        sources=set()
        with archive(idx) as tar:
            for m in tar:
                if m.name.endswith('/desc') and m.isfile():
                    s=tar.extractfile(m).read().decode('utf8')
                    fields={i.split('\n')[0]:i.split('\n')[1] for i in s.strip().split('\n\n')
                            if '\n' in i and i.startswith('%')}
                    name=fields.get('%FILENAME%')
                    if name in entries or name in native:
                        source_name=fields['%BASE%']+'-'+fields['%VERSION%']+'.src.tar.zst'
                        if name in entries:
                            require(name not in keys and entries[name]['source']==source_name,name)
                            require(entries[name]['sha256']==fields['%SHA256SUM%'],name)
                            keys.add(name)
                        if name in native:
                            require(fields['%SHA256SUM%']==native.pop(name),name)
                            sources.add(source_name)
        require(keys==set(entries),'Missing index record')
        require(not native and sources==set(record['native_sources']),'Native source coverage')
    for name,pin in entries.items():
        p=validate(folder,name)
        require(re.fullmatch(r'mingw-w64-[a-zA-Z0-9.+~_@-]+\.tar\.zst',name),name)
        require(p.is_file() and not p.is_symlink() and p.stat().st_size==pin['size'] and digest(p)==pin['sha256'],name)
        signature(folder,p)
    print('Verified',len(entries),'signed Windows source archives' if source else 'signed Windows runtime packages',flush=True)

@contextmanager
def archive(file):
    if sys.version_info>=(3,14):
        with tarfile.open(file,'r|*') as f:yield f
    else:
        z=WORK/'tools/7/7z.exe'
        require(digest(z.with_suffix('.dll'))=='500db9eb17f3c21b729ba41dd02ecfe1823da05028c7e4ba129084cc74cc364e','7-Zip library')
        require(digest(z)=='dc0493429fe28136fcb177a0e77c9875cbb3b0bff5f2f8eeba4df302e98cef76','7-Zip')
        with subprocess.Popen([z,'x',file,'-so','-bsp0','-bse2'],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as f:yield f
            while proc.stdout.read(1024*1024):pass
            require(proc.wait()==0,file.name)

def extract(folder,dest,record):
    for name,pin in record['packages'].items():
        wanted=pin['members']
        seen=set()
        if not wanted:continue
        with archive(folder/name) as tar:
            for m in tar:
                if m.name not in wanted:continue
                require(m.isfile() and m.name not in seen and m.size<150*1024**2,m.name)
                seen.add(m.name)
                for target in wanted[m.name]:
                    f=validate(dest,target)
                    f.parent.mkdir(exist_ok=True,parents=True)
                    if len(wanted[m.name])>1:
                        if target==wanted[m.name][0]:
                            data=tar.extractfile(m).read()
                        with f.open('xb') as stream:stream.write(data)
                    else:
                        with f.open('xb') as stream:shutil.copyfileobj(tar.extractfile(m),stream)
                    require(digest(f)==record['files'][target],target)
        require(seen==set(wanted),name+' missing members')
    check(dest,record)

def check(dest,record):
    def plain(path):
        return not path.is_symlink() and not getattr(path,'is_junction',lambda:False)()
    require(plain(dest) and dest.is_dir(),dest.name)
    files={}
    allowed={str(x) for path in record['files'] for x in PurePosixPath(path).parents}
    def failed(err):raise err
    for folder,dirs,items in os.walk(dest,onerror=failed):
        for name in dirs:
            sub=Path(folder)/name
            require(plain(sub) and sub.relative_to(dest).as_posix() in allowed,name)
        for name in items:
            p=Path(folder)/name
            require(plain(p) and p.is_file(),name)
            files[p.relative_to(dest).as_posix()]=digest(p)
    require(files==record['files'],'The local QEMU folder differs from the verified inventory')
    return len(files)

def prepare(folder,dest):
    record=json.loads(LOCK.read_text('utf8'))
    inputs(folder,record)
    if dest.exists():
        total=check(dest,record)
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent,prefix='runtime-') as name:
            path=Path(name)/'qemu'
            path.mkdir()
            extract(folder,path,record)
            path.rename(dest)
        total=check(dest,record)
    print('Windows QEMU files matched',total,flush=True)

def verify_sources(folder):
    record=json.loads(LOCK.read_text('utf8'))
    inputs(folder,record,True)
    covered={entry['source'] for entry in record['packages'].values()}
    covered.update(record['native_sources'])
    require(covered==set(record['sources']),'Source coverage')
