"""Write the Linux installer directly into its one ISO, in an isolated guest.

xorriso lays out the complete hybrid image with a sparse placeholder. SquashFS
writes to the assigned byte range. The second pass writes the remaining sectors
and must reproduce exactly that layout. The placeholder never enters the ISO.
"""
import os,sys,stat,hashlib,struct,json
from pathlib import Path
M=1024**2
S=2048
head=(b'nu_os.iso root start : 2.1-rc3.'*90)[:S]
tail=(b'nu_os.iso root end : 2.1-rc3.'*90)[:S]
where=Path('/mnt/iso/live/filesystem.squashfs')
dest=Path('/dev/vdd')
table=Path('Placement.json')
def must(ok,message):
    if not ok:raise ValueError(message)
def profile(mode):
    must(mode in ('sample','media'),'Output choice')
    return (6400*M,5120*M) if mode=='media' else (32*M,M)
def isolated(mode):
    capacity,count=profile(mode)
    must(__debug__ and sys.platform=='linux' and os.geteuid()==0 and Path.cwd()==Path('/run/nu') and
         Path('/nu-builder').is_file() and not Path('/sys/class/net/eth0').exists(),'Offline build appliance')
    p=Path('/sys/block/vdd')
    must(dest.resolve()==dest and stat.S_ISBLK(dest.stat().st_mode) and
         (p/'serial').read_text().strip()=='NU-FINAL-ISO' and int((p/'size').read_text())*512==capacity and
         (p/'ro').read_text().strip()=='0' and Path('/sys/block/vdc/ro').read_text().strip()=='1' and
         Path('/sys/block/vdc/serial').read_text().strip()=='NU-ORIGINAL' and
         not Path('/sys/block/vde').exists(),'Only the new output image')
    must(where.resolve()==where and not where.is_symlink() and Path('/mnt/iso').is_mount(),'Guest files')
    return capacity,count

def blank(f,n):
    must(n%S==0 and n>=2*S,'Placeholder length')
    f.truncate(0)
    f.seek(0)
    f.write(head)
    f.seek(n-S)
    f.write(tail)
    f.flush()
    must(f.tell()==n,'Complete placeholder')

def locate(reader,count,capacity):
    marks=[[],[]]
    total=0
    while part:=reader.read(4*M):
        must(len(part)%S==0 and total+len(part)<=capacity,'Preflight extent')
        if not total:header(part)
        for out,tag in zip(marks,(head,tail)):
            i=part.find(tag)
            if i<0:continue
            must(i%S==0 and part.count(tag)==1 and not out,'Single extent marker')
            out.append(total+i)
        total+=len(part)
    must(len(marks[0])==len(marks[1])==1,'Missing markers')
    base=marks[0][0]
    must(32*S<base and base+count<=total and base+count-S==marks[1][0],'Continuous extent required')
    return base

def header(b):
    must(b[510:512]==b'\x55\xaa' and b[32769:32774]==b'CD001' and b[65537:65542]==b'CD001','Hybrid ISO prefix')

def length(s,limit):
    must(len(s)==96 and s[:4]==b'hsqs' and struct.unpack_from('<H',s,28)[0]==4,'SquashFS 4')
    used=struct.unpack_from('<Q',s,40)[0]
    n=(used+4095)//4096*4096
    must(512<used<=n<=limit and n>=2*S,'Declared root length')
    return n

def digest(r,n):
    h=hashlib.sha256()
    md=hashlib.md5(usedforsecurity=False)
    while n:
        piece=r.read(min(n,4*M))
        must(piece and len(piece)<=n,'Filesystem input')
        h.update(piece)
        md.update(piece)
        n-=len(piece)
    return h.hexdigest(),md.hexdigest()

def splice(reader,out,base,n,limit):
    must(base>32*S and base%S==0 and n>=2*S and n%S==0 and base+n<=limit,'Placement bounds')
    at=0
    def consume(k):
        nonlocal at
        data=reader.read(k)
        must(len(data)==k and at+k<=limit,'Incomplete ISO')
        if at==0:header(data)
        at+=k
        return data
    # All writes are whole ISO sectors. Never write into the root extent.
    out.seek(0)
    while at<base:
        data=consume(min(4*M,base-at))
        must(out.write(data)==len(data),'Prefix write')
    must(consume(S)==head,'Start moved')
    empty=bytes(4*M)
    while at<base+n-S:
        data=consume(min(4*M,base+n-S-at))
        must(data==empty[:len(data)],'Discontinuous file')
    must(consume(S)==tail,'End moved')
    out.seek(at)
    while data:=reader.read(4*M):
        must(at+len(data)<=limit and not len(data)%S,'ISO tail')
        must(out.write(data)==len(data),'Tail write')
        at+=len(data)
    must(at>=base+n and at==out.tell(),'Written image length')
    return at

def mark(mode):
    capacity,n=isolated(mode)
    must(not os.path.lexists(where) and not os.path.lexists(table),'Fresh marker')
    with where.open('xb') as f:blank(f,n)
    for name,length in (('sha256sum.txt',64),('md5sum.txt',32)):
        p=Path('/mnt/iso')/name
        must(p.is_file() and not p.is_symlink(),'Prepared list')
        with p.open('ab') as z:z.write(b'0'*length+b'  ./live/filesystem.squashfs\n')
def measure(mode):
    capacity,count=isolated(mode)
    base=locate(sys.stdin.buffer,count,capacity)
    with table.open('x') as out:json.dump(dict(base=base,mode=mode),out)
    print(base)
def root(mode):
    capacity,_=isolated(mode)
    rec=json.loads(table.read_bytes())
    base=rec['base']
    must(rec['mode']==mode and base%S==0 and 32*S<base<capacity-2*S,'Prepared range')
    with dest.open('rb',buffering=4*M) as r:
        r.seek(base)
        n=length(r.read(96),capacity-base)
        r.seek(base)
        sha,md=digest(r,n)
    must(n>4096*M if mode=='media' else n<16*M,'Root size')
    for key,h in [('sha256sum.txt',sha),('md5sum.txt',md)]:
        path=Path('/mnt/iso')/key
        b=path.read_bytes()
        line=b'  ./live/filesystem.squashfs\n'
        expected=b'0'*len(h)+line
        must(b.endswith(expected) and b.count(line)==1,'Hash placeholder')
        with path.open('r+b') as out:
            out.seek(-len(expected),2)
            out.write(h.encode('ascii'))
    with where.open('r+b') as out:blank(out,n)
    with Path('Root.json').open('x') as out:json.dump(dict(base=base,n=n,mode=mode,sha256=sha),out)
    print('NU-ROOT-RANGE',base,n,sha,flush=True)
def write(mode):
    capacity,_=isolated(mode)
    v=json.loads(Path('Root.json').read_bytes())
    base,n=v['base'],v['n']
    must(v['mode']==mode and v['base']==json.loads(table.read_bytes())['base'] and where.stat().st_size==n,'Same layout')
    with dest.open('r+b',buffering=0) as f:
        nbytes=splice(sys.stdin.buffer,f,base,n,capacity)
        f.flush();os.fsync(f.fileno())
    h=hashlib.sha256()
    with dest.open('rb',buffering=4*M) as f:
        remain=nbytes
        while remain:
            b=f.read(min(4*M,remain))
            must(b,'Readback')
            h.update(b)
            remain-=len(b)
    doc={'bytes':nbytes,'sha256':h.hexdigest()}
    with Path('Written.json').open('x') as out:out.write(json.dumps(doc,indent=2)+'\n')
    print('NU-ISO-SENT',nbytes,h.hexdigest(),flush=True)
if __name__=='__main__':
    must(len(sys.argv)==3,'Stage and mode')
    {'mark':mark,'measure':measure,'root':root,'write':write}[sys.argv[1]](sys.argv[2])
