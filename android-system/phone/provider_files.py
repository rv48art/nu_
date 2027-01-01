"""Locate the unmodified Cuttlefish companion process and its shared objects.

Only ordinary ELF files in the exact ARM64 host release are eligible. No
firmware signing files, userdata or personal information enter this VM.
"""
import re,tarfile,struct,hashlib,sys,json,os,shutil
from pathlib import Path
w=Path(os.environ['NU_WORK'])
root=w/'arm-phone/inputs/cf-companion'
archive=Path(os.environ['NU_ASSETS'])/'Cuttlefish/cvd-host_package-arm64.tar.gz'
host_hash='9ed4d0968e8710300d2aef3c7b3d73228528a517e13956c4082ae77f732b9b1b'
exe_hash='d3dd54436d2b65ab08b28e90b59d8838a24ec23d9926a56df7f9cbda436cbc79'
def digest(b):return hashlib.sha256(b).hexdigest()
def check(y,reason):
    if not y:raise ValueError(reason)
def dependencies(b):
    check(b[:6]==b'\x7fELF\x02\x01' and b[18:20]==b'\xb7\0','ELF64 ARM')
    start=struct.unpack_from('<Q',b,32)[0]
    size,n=struct.unpack_from('<HH',b,54)
    check(size==56 and 1<=n<=100 and start+n*size<=len(b),'ELF program headers')
    mapping=[];dyn=[]
    for i in range(n):
        typ,flags,j,address,_,length,_,_=struct.unpack_from('<II6Q',b,start+i*size)
        if typ==1:mapping.append((j,address,length))
        if typ==2:
            check(length%16==0 and 0<length<=8192 and j+length<=len(b),'Link table')
            dyn=list(struct.iter_unpack('<QQ',b[j:j+length]))
    names=[v for k,v in dyn if k==1]
    if not names:return []
    tab,=[v for k,v in dyn if k==5]
    start,=[t+tab-a for t,a,n in mapping if a<=tab<a+n]
    result=[]
    for offset in names:
        j=start+offset
        name=b[j:b.index(b'\0',j,j+128)].decode('ascii')
        check(re.fullmatch(r'[A-Za-z0-9._+-]{1,125}',name) and '..' not in name,'Library name')
        result.append(name)
    return result
def load():
    check(w.resolve()==w and w.drive=='D:' and root.resolve()==root,'Staging path')
    info=root/'libraries.json'
    check(info.resolve()==info and info.stat().st_size<65536,'Manifest')
    check(digest(info.read_bytes())=='a6f06156626239a32ec215227d603f476b0c7d0401fbb0a8cf90e3e8076550b6','Pinned ARM64 host library inventory')
    record=json.loads(info.read_bytes())
    check(record['archive']==host_hash and record['files']['bin/secure_env']==exe_hash,'Official host release')
    available={}
    for path,sha in record['files'].items():
        check(path=='bin/secure_env' or re.fullmatch(r'lib64/[A-Za-z0-9_+.-]+[.]so(?:[.][0-9]+)*',path),'Library destination')
        f=root/path
        check(f.resolve()==f and f.is_file() and f.stat().st_nlink==1 and f.stat().st_size<=80*1024**2,'Local library')
        body=f.read_bytes()
        check(digest(body)==sha,'Dependency hash')
        available[path]=body
    for name,b in available.items():
        check(all('lib64/'+k in available for k in dependencies(b)),'Closure '+name)
    return available
def prepare():
    check(w.resolve()==w and w.drive=='D:' and root.resolve()==root and not root.exists(),'Use a new provider directory')
    check(archive.drive=='E:' and archive.resolve()==archive and archive.stat().st_size==785835680,'Cuttlefish ARM64 host')
    check(shutil.disk_usage(w).free>1200*1024**2,'Free space')
    digestor=hashlib.sha256()
    class Data:
        def read(self,n):
            data=source.read(n);digestor.update(data);return data
    libs={}
    with archive.open('rb') as source:
        with tarfile.open(fileobj=Data(),mode='r|gz',bufsize=2*1024**2) as t:
            for i,m in enumerate(t):
                check(i<384,'Unexpected archive length')
                name=m.name.removeprefix('./')
                if name!='bin/secure_env' and not re.fullmatch(r'lib64/[A-Za-z0-9_.+-]+[.]so(?:[.][0-9]+)*',name):continue
                if m.size>80*1024**2:continue
                check(name not in libs and m.isfile() and m.size>0,'Expected ordinary file in official archive')
                data=t.extractfile(m).read()
                check(len(data)==m.size,'Complete ELF file')
                libs[name]=data
        while data:=source.read(2*1024**2):digestor.update(data)
    check(i==382 and digestor.hexdigest()==host_hash and digest(libs['bin/secure_env'])==exe_hash,'Official input')
    needed=['bin/secure_env']
    index={}
    while needed:
        p=needed.pop()
        if p in index:continue
        check(p in libs,'Missing host library '+p)
        index[p]=digest(libs[p])
        needed.extend('lib64/'+n for n in dependencies(libs[p]))
    print('Host dependencies',len(index)-1,sum(len(libs[k]) for k in index),flush=True)
    root.mkdir()
    for path in index:
        f=root/path
        f.parent.mkdir(exist_ok=True)
        with f.open('xb') as out:out.write(libs[path])
    (root/'libraries.json').write_bytes((json.dumps(dict(archive=host_hash,files=index),sort_keys=True,indent=2)+'\n').encode())
    print('Checked',len(load()),'AArch64 binaries',digest((root/'libraries.json').read_bytes()))
if __name__=='__main__':prepare()
