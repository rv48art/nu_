# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage two native Android builds from the frozen authenticated Termux archive and official CVDs."""
from pathlib import Path
import hashlib,tarfile,os,io,sys,json,shutil,re,subprocess
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_engine as c
HERE=Path(__file__).resolve().parents[1]

LOCK=json.loads((HERE/'tools/native.lock.json').read_text('utf8'))
def read(path,sha):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("Digest mismatch "+path.name)
    return raw
def tar(path,sha):
    raw=io.BytesIO(read(path,sha))
    if raw.read(8)!=b'!<arch>\n':raise ValueError("Not a Debian archive")
    while head:=raw.read(60):
        name=head[:16].decode().strip().rstrip('/')
        size=int(head[48:58]);body=raw.read(size)
        if size%2:raw.read(1)
        if name.startswith('data.tar.'):return tarfile.open(fileobj=io.BytesIO(body),mode='r:*')
    raise ValueError("Missing data archive")
def data(src,arch,payload):
    items=c.catalog(payload,arch,lambda name,size:c.local(arch+'.bz2'))
    plan=json.loads(c.local(arch+'.json'))
    if c.compare(plan,items):raise ValueError('Signed package selection differs from the lock file')
    for p in plan:
        candidate=src/'pkg'/Path(p['Filename']).name.replace(':','%3a')
        if candidate.stat().st_size!=int(p['Size']):raise ValueError(candidate.name)
        yield p,candidate
def native(src,out,arch,abi,elf,payload):
    libs={};aliases={};package={};programs={}
    for p,file in data(src,arch,payload):
        with tar(file,p['SHA256']) as a:
            for m in a:
                path=m.name.split('/usr/')[-1];name=path.split('/')[-1]
                if m.isfile() and re.fullmatch(r'share/doc/[^/]+/(?:copyright|LICENSE[^/]*)',path,re.I):
                    q=out/'notices'/p['Package']/name;q.parent.mkdir(parents=True,exist_ok=True)
                    q.write_bytes(a.extractfile(m).read())
                if path in ('bin/clamscan','bin/clamd','bin/freshclam','bin/sigtool') and p['Package']=='clamav' and m.isfile():
                    programs[name]=a.extractfile(m).read()
                if (path,p['Package']) in (('bin/xz','xz-utils'),('bin/gpgv','gpgv')) and m.isfile():
                    programs[name]=a.extractfile(m).read()
                if path=='etc/clamav/certs/clamav.crt' and p['Package']=='clamav' and m.isfile():
                    (out/'clamav.crt').write_bytes(a.extractfile(m).read())
                if path=='etc/tls/cert.pem' and m.isfile() and p['Package']=='ca-certificates':
                    (out/'ca.pem').write_bytes(a.extractfile(m).read())
                if not re.fullmatch(r'lib/lib[^/]+\.so(\.[0-9.]+)?',path):continue
                if m.isfile():
                    libs[name]=a.extractfile(m).read();package[name]=p['Package']
                elif m.issym():aliases[name]=Path(m.linkname).name
    if set(programs)!={'clamscan','clamd','freshclam','sigtool','gpgv','xz'}:raise ValueError('Missing tools')
    dest=out/'native'/abi
    if dest.exists():
        if dest.resolve()!=dest:raise ValueError('Unexpected output link')
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    def inspect(path):
        result=subprocess.run([elf,'-d','-l',path],text=True,check=True,capture_output=True).stdout
        if 'TEXTREL' in result:raise ValueError('Non-relocatable ELF')
        for line in result.splitlines():
            if line.strip().startswith('LOAD '):
                if int(line.split()[-1],0)<16384:raise ValueError('Page alignment '+path.name)
        return re.findall(r'NEEDED\).*?\[(.*?)\]',result)
    needed=set();manifest={}
    for prog,b in programs.items():
        path=dest/('libnu_'+prog+'.so');path.write_bytes(b)
        needed.update(inspect(path));manifest[path.name]={'xz':'xz-utils','gpgv':'gpgv'}.get(prog,'clamav')
    platform={'libc.so','libm.so','libdl.so','liblog.so','libandroid.so'}
    while needed:
        lib=needed.pop()
        if lib in platform or lib in manifest:continue
        real=lib
        for i in range(10):
            if real not in aliases:break
            real=aliases[real]
        if real not in libs or not re.fullmatch(r'lib[A-Za-z0-9_+.-]+\.so(?:\.[0-9.]+)?',lib):raise ValueError('Missing '+lib)
        if 'unrar' in real:raise ValueError('Unexpected non-free component')
        path=dest/lib;path.write_bytes(libs[real])
        manifest[lib]=package[real];needed.update(inspect(path))
    print(abi,len(manifest),'ELFs, all 16 KiB aligned.')
    (out/(abi+'.json')).write_text(json.dumps(dict(sorted(manifest.items())),indent=2)+'\n',encoding='utf8')
def main(work,src,db,gpgv):
    c.BASE=src
    payload,stamp=c.authenticated(c.local('InRelease.latest'),gpgv)
    print('PASS  Signed Termux snapshot',stamp.isoformat(),c.FINGERPRINT)
    out=work/'payload'
    out.mkdir(parents=True,exist_ok=True)
    (out/'termux-autobuilds.gpg').write_bytes(read(src/'termux-autobuilds.gpg',LOCK['termux-autobuilds.gpg']))
    sdk=Path(os.environ['ANDROID_HOME'])
    elf=sdk/'ndk/28.1.13356709/toolchains/llvm/prebuilt'/('windows-x86_64/bin/llvm-readelf.exe' if os.name=='nt' else 'linux-x86_64/bin/llvm-readelf')
    for arch,abi in [('aarch64','arm64-v8a'),('x86_64','x86_64')]:native(src,out,arch,abi,elf,payload)
    for name in ('main.cvd','daily.cvd','bytecode.cvd'):
        raw=read(db/name,LOCK[name]);(out/name).write_bytes(raw)
        print(name,len(raw),raw[:62])
    if not (out/'ca.pem').is_file():raise ValueError("Missing certificate store")
if __name__=='__main__':main(*(Path(a).resolve() for a in sys.argv[1:]))
