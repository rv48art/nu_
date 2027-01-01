# SPDX-License-Identifier: GPL-3.0-or-later
"""Read only selected, signature-verified ClamAV scanner files.
No installation scripts from the upstream package are executed.
"""
from pathlib import Path
import hashlib,os,re,shutil,struct,tarfile,json,stat
version='1.4.7'
ceiling=150000000
keyhash='8caffabffbc85f12e145c9bb69b704369d7731c98d751ac123edc130c00d81b5'
signer='5BADCA2665EF59DCF8A23D8B707F0DB480836771'
pins={'arm64':'5b2cc6dc1b33847736fa86bb1293afc462241cdecbb6a9f64b434dd90b1ac214',
      'amd64':'3bbb8ac72e9f9238d51ec6d52d8c34ab78967061ce6d15908fcbe4c4fb2bea3a'}
architectures={'aarch64':'arm64','x86_64':'amd64'}
programs=('bin/clamscan','bin/sigtool')
libraries=('lib/libclamav.so.12','lib/libclammspack.so.0')
files=programs+libraries
def need(test,reason):
    if not test:raise ValueError(reason)
def sha(f):
    with f.open('rb') as raw:return hashlib.file_digest(raw,'sha256').hexdigest()
def patch(v):
    need(type(v) is str and re.fullmatch(r'1\.4\.[1-9][0-9]{0,3}',v),'Unsupported LTS version')
    return int(v.split('.')[-1])
def name(arch,v):
    patch(v)
    need(arch in pins,'Unknown architecture')
    cpu,=[k for k,x in architectures.items() if x==arch]
    return 'clamav-'+v+'.linux.'+cpu+'.deb'
def elf(header,arch):
    need(len(header)>64 and header.startswith(b'\x7fELF\x02\x01') and struct.unpack_from('<H',header,18)[0]==
        {'arm64':183,'amd64':62}[arch],'Incorrect architecture')
    off=struct.unpack_from('<Q',header,32)[0]
    size,n=struct.unpack_from('<HH',header,54)
    need(size==56 and 0<n<=128 and off+size*n<=len(header),'Invalid ELF headers')
    regions=[struct.unpack_from('<IIQQQQQQ',header,off+size*i) for i in range(n)]
    loads=[r for r in regions if r[0]==1]
    page=16384 if arch=='arm64' else 4096
    need(loads and all(r[-1]>=page and (r[2]-r[3])%page==0 for r in loads),'Incompatible segment alignment')
def extract(pkg,where,arch,v,pin):
    need(pkg.name==name(arch,v) and pkg.stat().st_size<=ceiling and pkg.resolve()==pkg and sha(pkg)==pin,'Release hash mismatch')
    need(patch(v)>=patch(version) and (v!=version or pin==pins[arch]),'Release pin')
    need(where.is_dir() and where.resolve()==where and not any(where.iterdir()),'New extraction directory')
    found={}
    for folder in ('bin','lib'):
        d=where/folder;d.mkdir(mode=0o755);d.chmod(0o755)
    with pkg.open('rb') as raw:
        need(raw.read(8)==b'!<arch>\n','Package header')
        while h:=raw.read(60):
            need(len(h)==60 and h[58:]==bytes([96,10]),'Truncated package')
            length=int(h[48:58].strip())
            need(0<length<=ceiling,'Package section')
            if h[:16].startswith(b'data.tar.'):break
            raw.seek(length+length%2,1)
        else:raise ValueError('Missing package data')
        with tarfile.open(fileobj=raw,mode='r|*') as tar:
            for i,rec in enumerate(tar):
                need(i<18000,'Unexpected package layout')
                if not rec.isfile():continue
                k=rec.name.removeprefix('./').removeprefix('usr/local/')
                candidate=k if k in programs else None
                for lib in libraries:
                    if re.fullmatch(re.escape(lib)+r'(?:\.[0-9]+){0,3}',k):candidate=lib
                if candidate is None:continue
                need(candidate not in found and 64<rec.size<90000000,'Duplicate or oversized program')
                dst=where/candidate
                with tar.extractfile(rec) as r,dst.open('xb') as f:
                    header=r.read(16384)
                    elf(header,arch)
                    f.write(header)
                    shutil.copyfileobj(r,f,1024**2)
                    f.flush();os.fsync(f.fileno())
                need(dst.stat().st_size==rec.size,'Truncated file')
                dst.chmod(0o755 if candidate in programs else 0o644)
                found[candidate]=sha(dst)
    need(set(found)==set(files),'Incomplete ClamAV engine')
    row=dict(version=v,architecture=arch,package=pin,contents=found)
    info=where/'engine.json'
    with info.open('xb') as f:
        f.write((json.dumps(row,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
    info.chmod(0o644)
    return row
