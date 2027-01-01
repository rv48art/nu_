"""Use the Debian Live 13.8 XFCE disc pinned by the nu_ OS desktop release."""
from host import *
import struct,sys,stat
version='debian-live-13.8.0-amd64-xfce.iso'
pinned='71e9088e8ed73828d77c28a2f6da8b0d1885c0fe669ef359beb1aa92316358786e1cf15cfa9fe2fc84f1746dc38275acbe56f1aad67496b8e6be73c716fcbd45'
input_dir=w/'inputs'
base=input_dir/version
tree=w/'tools/live'
def fetch():
    f=prev/'build-inputs/downloads'/version
    if not base.exists():
        assert base.resolve()==base and f.resolve()==f and f.stat().st_size==3847454720
        assert shutil.disk_usage(w).free>12900*1024**2
        with f.open('rb') as r,base.open('xb') as g:
            shutil.copyfileobj(r,g,4*1024**2)
    assert base.resolve()==base and base.stat().st_size==3847454720
    with base.open('rb') as r:
        if hashlib.file_digest(r,'sha512').hexdigest()!=pinned:
            raise ValueError('Debian base digest mismatch')
    print('Debian 13.8 XFCE SHA512 matches',base.stat().st_size,flush=True)
def record(b):
    pos=struct.unpack_from('<I',b,2)[0]*2048
    n=struct.unpack_from('<I',b,10)[0]
    assert n<=3847454720-pos and b[0]==len(b)
    name=b[33:33+b[32]].split(b';')[0].decode('ascii').lower().rstrip('.')
    return name,(pos,n)
def inspect():
    with base.open('rb') as r:
        def block(pos,n):
            r.seek(pos);b=r.read(n);assert len(b)==n
            return b
        def content(node):
            assert node[1]<2*1024**2
            data=block(*node);i=0
            dirs={}
            while i<len(data):
                if not data[i]:
                    i=(i//2048+1)*2048;continue
                k,v=record(data[i:i+data[i]])
                if k not in ('\x00','\x01'):dirs[k]=v
                i+=data[i]
            return dirs
        pvd=block(16*2048,2048)
        assert pvd[:6]==b'\x01CD001'
        root=content(record(pvd[156:156+pvd[156]])[1])
        files=content(root['live'])
        print('ISO',list(files)[:35],flush=True)
        for k in ['vmlinuz','initrd.img']:
            pos,n=files[k]
            assert 4*1024**2<n<220*1024**2
            b=block(pos,n)
            out=tree/k
            out.parent.mkdir(exist_ok=True,parents=True)
            if not out.exists():
                with out.open('xb') as f:f.write(b)
            assert sha(out)==hashlib.sha256(b).hexdigest()
            print(k,n,sha(out),flush=True)
if __name__=='__main__':fetch();inspect()
