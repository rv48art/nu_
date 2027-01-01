"""Package the architecture-independent assistant data without recompressing quantized weights."""
from host import *
import io,gzip
from payload import save
STAMP=1798416000
version='2.1~rc1-1'
packages=w/'out/packages'
modelname='nu-auku-data_'+version+'_all.deb'
def header(name,n):
 assert 0<=n<10**10 and len(name)<=15
 line=f'{name+"/":<16}{STAMP:<12}{0:<6}{0:<6}{"100644":<8}{n:<10}'+'\x60\n'
 assert len(line)==60
 return line.encode('ascii')
def emit(tar,name,source):
    key='./'+name
    m=tarfile.TarInfo(key);m.uid=m.gid=0;m.uname=m.gname='root';m.mtime=STAMP
    assert not '..' in name and not name.startswith('/')
    m.mode=0o644
    if source is None:
        m.mode=0o755;m.type=tarfile.DIRTYPE
        tar.addfile(m)
    elif isinstance(source,bytes):
        m.size=len(source)
        tar.addfile(m,io.BytesIO(source))
    else:
        m.size=source.stat().st_size
        with source.open('rb') as f:tar.addfile(m,f)
def make_models():
    files={}
    proof=(dev/'desktop/inputs.json')
    pins=json.loads(proof.read_bytes())
    for name in ('ggml-tiny.bin','Qwen3-0.6B-Q8_0.gguf'):
        file=prev/'build-inputs/models'/name
        assert file.resolve()==file and file.stat().st_size==pins[name][2] and sha(file)==pins[name][1]
        files['usr/lib/nu-os/assistant/'+name]=file
        print('Pinned local weight',name,pins[name][2],flush=True)
    for k in ('copyright','assistant-MIT.txt'):
        files['usr/share/doc/nu-auku-data/'+k]=(dev/'overlay/usr/share/doc/nu-os'/k).read_bytes().replace(b'nu_ OS 2.0 RC4',b'nu_ OS 2.1 RC1')
    files['usr/share/doc/nu-auku-data/inputs.json']=proof.read_bytes()
    size=sum((v.stat().st_size if isinstance(v,Path) else len(v)) for v in files.values())
    control=f'''Package: nu-auku-data
Version: {version}
Architecture: all
Section: misc
Priority: optional
Installed-Size: {(size+1023)//1024+20}
Maintainer: nu_ OS project <maintainers@nu-os.invalid>
Conflicts: nu-os-workspace
Description: Local text and speech recognition data for auku_
 Provides the Qwen3 0.6B Q8 and Whisper tiny model files used by the
 desktop application. Inference is local and does not require an account.
'''.encode()
    sums=b''
    for k,v in files.items():
        h=hashlib.md5(usedforsecurity=False)
        if isinstance(v,Path):
            with v.open('rb') as f:
                while q:=f.read(4*1024**2):h.update(q)
        else:h.update(v)
        sums+=(h.hexdigest()+'  '+k+'\n').encode()
    blob=io.BytesIO()
    with tarfile.open(fileobj=blob,mode='w:',format=tarfile.GNU_FORMAT) as t:
        emit(t,'control',control)
        emit(t,'md5sums',sums)
    meta=gzip.compress(blob.getvalue(),compresslevel=6,mtime=0)
    packages.mkdir(exist_ok=True,parents=True)
    dst=packages/modelname
    assert dst.resolve()==dst and not dst.exists()
    with dst.open('xb') as f:
        f.write(b'!<arch>\n')
        for k,b in [('debian-binary',b'2.0\n'),('control.tar.gz',meta)]:
            f.write(header(k,len(b)));f.write(b)
            if len(b)%2:f.write(b'\n')
        pos=f.tell();f.write(header('data.tar',0))
        dirs=sorted({d.as_posix() for k in files for d in Path(k).parents if d!=Path('.')})
        with tarfile.open(fileobj=f,mode='w:',format=tarfile.GNU_FORMAT) as tar:
            for k in dirs:emit(tar,k+'/',None)
            for k,v in files.items():emit(tar,k,v)
        end=f.tell()
        f.seek(pos);f.write(header('data.tar',end-pos-60))
        f.flush();os.fsync(f.fileno())
    with dst.open('rb') as f:
        f.seek(pos+60)
        with tarfile.open(fileobj=f,mode='r:') as tar:
            assert len(tar.getmembers())==len(files)+len(dirs)
            for m in tar:
                k=m.name[2:]
                if m.isdir():
                    assert k in dirs and m.mode==0o755
                    continue
                with tar.extractfile(m) as r:
                    h=hashlib.file_digest(r,'sha256').hexdigest()
                    assert h==(pins[Path(k).name][1] if isinstance(files[k],Path) else hashlib.sha256(files[k]).hexdigest())
    print('Local model package',dst.stat().st_size,sha(dst),flush=True)
if __name__=='__main__':make_models()
