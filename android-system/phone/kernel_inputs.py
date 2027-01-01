"""Read the pinned Android 17 ARM reference kernel and its vendor modules.
Only disposable test VMs consume these in-memory files. No device I/O.
"""
from pathlib import Path,PurePosixPath
import ctypes,hashlib,struct,os,re,zlib
stock=Path(os.environ['NU_WORK'])/'arm-phone/stock'
def verify(value,why):
    if not value:raise ValueError(why)
def digest(b):return hashlib.sha256(b).hexdigest()
def pinned(f,h):
    verify(f.resolve()==f and f.drive=='D:' and f.is_file() and f.stat().st_size<=67108864,'Input '+f.name)
    b=f.read_bytes();verify(digest(b)==h,'Check '+f.name)
    return b
def legacy(b):
    lib=Path(os.environ['NU_PWORK'])/'tools/qemu/liblz4.dll'
    pinned(lib,'442ffdf3924a0b0cd1f61531879d6ae22d13aa117db3fb836c8a3f585b48e553')
    dll=ctypes.CDLL(str(lib))
    unpack=dll.LZ4_decompress_safe
    unpack.argtypes=[ctypes.c_char_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int]
    unpack.restype=ctypes.c_int
    capacity=8*1024**2
    block=ctypes.create_string_buffer(capacity)
    verify(b[:4]==b'\x02\x21\x4c\x18','Legacy LZ4')
    p=4;out=bytearray()
    while p<len(b):
        size=struct.unpack_from('<I',b,p)[0];p+=4
        if p==len(b) and size==len(out):break
        verify(0<size<=capacity+65536 and p+size<=len(b),'LZ4 block')
        count=unpack(b[p:p+size],block,size,capacity);p+=size
        verify(0<count<=capacity and len(out)+count<=128*1024**2,'LZ4 result')
        out.extend(block.raw[:count])
    return bytes(out)
def cpio(b):
    rows={};offset=0
    while offset<len(b):
        if b[offset:offset+6]!=b'070701':
            verify(not any(b[offset:]),'Unexpected CPIO data')
            break
        fields=[int(b[k:k+8],16) for k in range(offset+6,offset+110,8)]
        mode,size,n=fields[1],fields[6],fields[11]
        offset+=110
        verify(0<n<=1024 and offset+n<=len(b) and b[offset+n-1]==0,'CPIO name')
        name=b[offset:offset+n-1].decode('utf8')
        offset=(offset+n+3)&~3
        verify(offset+size<=len(b),'CPIO data')
        data=b[offset:offset+size];offset=(offset+size+3)&~3
        if name=='TRAILER!!!':
            verify(not any(b[offset:]),'Multiple CPIOs')
            break
        verify(not name.startswith('/') and '..' not in PurePosixPath(name).parts and '\\' not in name and '\0' not in name,'Path')
        if mode&0o170000==0o100000:
            verify(name not in rows,'Duplicate file')
            rows[name]=data
    return rows
def reference():
    boot=pinned(stock/'boot.img','a4fd57d105dbcb918210906f7004ca5034261d8ddf5c4056985bf674b0e40dac')
    verify(boot[:8]==b'ANDROID!' and struct.unpack_from('<I',boot,40)[0]==4,'Android boot header')
    k=boot[4096:4096+struct.unpack_from('<I',boot,8)[0]]
    verify(k[56:60]==b'ARM\x64' and digest(k)=='58e576d443dd42608f1d0d00367400cb8967bcdde83031ea3b184bbb55bed1a3','Kernel')
    v=pinned(stock/'vendor_boot.img','7830b72f14e3f035bce209f5dc7518ed7a5d533fcb803b546ca830ce527dd69a')
    verify(v[:8]==b'VNDRBOOT' and struct.unpack_from('<II',v,8)==(4,2048),'Vendor format')
    header,dtb,addr,table,num,entry,config=struct.unpack_from('<IIQIIII',v,2096)
    size=struct.unpack_from('<I',v,24)[0]
    verify(header==2128 and size==19875363 and num==1 and table==entry==108,'Vendor ramdisk count')
    align=lambda n:(n+2047)&~2047
    start=align(header);ts=start+align(size)+align(dtb)
    verify(struct.unpack_from('<II',v,ts)==(size,0),'Ramdisk length and offset')
    entries=cpio(legacy(v[start:start+size]))
    return k,entries
if __name__=='__main__':
    k,rows=reference()
    print('Kernel',len(k),'regular files',len(rows))
    for name,b in rows.items():
        if name.endswith(('modules.dep','modules.load','modules.alias')) and 'alias' not in name:
            print(name,len(b),*[l for l in b.decode().splitlines() if any(token in l for token in ('virtio','pci-host','binder','rng','vsock'))],sep='\n')
        elif not name.endswith('.ko'):print(name,len(b))
