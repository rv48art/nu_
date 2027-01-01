"""Bounded streaming reads for the private Android phone ZIP.
Whole-archive SHA-256, native sector reads and the independent Java check are
separate. Only plain image entries with their exact signed lengths are read.
"""
from pathlib import Path
import hashlib,zipfile
unit=8*1024**2
names=('system.img','system_ext.img','product.img')
def check(v,message):
    if not v:raise ValueError(message)
def consume(source,size):
    h=hashlib.sha256()
    remaining=size
    while remaining:
        buf=source.read(min(remaining,unit))
        check(buf and len(buf)<=remaining,'Truncated phone payload')
        h.update(buf)
        remaining-=len(buf)
    check(not source.read(1),'Extra phone payload')
    return h.hexdigest()
def identity(f):
    check(f.is_file() and f.resolve()==f and not f.is_symlink(),'Regular archive file')
    t=f.stat()
    check(t.st_nlink==1 and 0<t.st_size<=145*2**30,'Archive length')
    return (t.st_dev,t.st_ino,t.st_mtime_ns,t.st_size)
def inspect(f,images,*,progress=False):
    first=identity(f)
    check(tuple(sorted(images))==('product','system','system_ext'),'Three signed partitions')
    with f.open('rb',buffering=unit) as raw:
        with zipfile.ZipFile(raw,'r') as z:
            check(tuple(z.namelist())==names and not z.comment,'Names and order')
            for n in names:
                info=z.getinfo(n)
                row=images[Path(n).stem]
                size=row['bytes']
                check(type(size) is int and 64*2**20<size<=48*2**30 and size%4096==0,'Signed payload size')
                check(info.file_size==size and info.compress_type==zipfile.ZIP_DEFLATED and
                      info.flag_bits==0 and not info.is_dir(),'Image type and size '+n)
                with z.open(info) as r:
                    check(consume(r,size)==row['sha256'],'Partition SHA-256 '+n)
                if progress:print('Verified',n,flush=True)
        raw.seek(0)
        if progress:print('Reading complete archive',first[-1],'bytes',flush=True)
        digest=consume(raw,first[-1])
    check(identity(f)==first,'Archive changed while verifying')
    return digest
